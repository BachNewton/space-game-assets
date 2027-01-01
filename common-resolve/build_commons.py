"""The commons of the Common Resolve: a garden in the middle, food to port, sound to starboard, and a wall where everybody aboard has a cup.

    python tools/run_blender.py --shape common-resolve/build_commons.py      writes common_resolve_commons.glb
    python tools/plant_in.py common-resolve/common_resolve_commons.glb       puts the plants in, after finish.py
    python common-resolve/build_commons.py <file.jpg>                        draws its papers, hangings and floors (ordinary Python)

Axes as in the ship: bow -Y, port +X, up +Z, with the origin on the floor in the middle of the room; Ship_Origin says where the ship's own origin lies.
Door_17 of common_resolve_hallways.glb closes the opening in the -Y wall. Hide the ship's View_Room_Commons where this room is shown.
The cups: two racks of 26 places in 6 rows, one place for each of the 310 people aboard and two to spare. A cup that stories need is a node Cup_<who>; "there" is as built, "gone" hides it, "turned"
sets its rotation to the extras' turned: whoever died has the cup left in its place, turned over. Cup_Place_First_Officer is an empty place among the officers'.
Table_Two is laid for two. Hide Table_Two_Second and it is laid for one.
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
SHEET = (4096, 4096)
BOARDS = [(0, 128 * k, 2048, 122) for k in range(12)]            # floor boards, 2.4 m x 0.16 m; the last four are worn pale
SLABS = [(2048 + 512 * (k % 4), 256 * (k // 4), 504, 248) for k in range(8)]
CLOTHS = [(520 * k, 1560, 512, 1180) for k in range(4)]
CHILD = [(2090 + 500 * (k % 4), 1560 + 380 * (k // 4), 490, 368) for k in range(8)]
MENU, ROTA, LOST, CHOIR, SCORE = (0, 2780, 760, 980), (780, 2780, 620, 820), (1420, 2780, 620, 420), (1420, 3220, 620, 500), (2090, 2400, 640, 880)
CHALK, WATERED = (2090, 3300, 1960, 760), (2750, 2400, 620, 420)


def draw(path):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    rng = np.random.default_rng(11)
    sheet = Image.new("RGB", SHEET, (60, 60, 60))
    font = lambda n, s: ImageFont.truetype("C:/Windows/Fonts/" + n, s)     # noqa: E731
    hand, script, print_ = "Inkfree.ttf", "segoepr.ttf", "bahnschrift.ttf"

    def noise(w, h, a, b):
        return np.asarray(Image.fromarray(rng.normal(size=(max(2, b), max(2, a))).astype(np.float32)).resize((w, h), Image.BICUBIC))
    put = lambda a, r: sheet.paste(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize(r[2:]), r[:2])     # noqa: E731
    for k, r in enumerate(BOARDS):               # oak, darkened by oil; where people walk it is pale and its grain stands open
        w, h = r[2:]
        y = np.linspace(0, 1, h)[:, None] + .10 * noise(w, h, 7, 3) + .02 * noise(w, h, 40, 6)
        grain = .5 + .5 * np.sin(y * (26 + 5 * (k % 4)) + 6 * noise(w, h, 4, 2))
        fine = noise(w, h, 90, 122)
        worn = k >= 8
        base = np.array((.400, .265, .160) if worn else (.300, .180, .102)) * (1 + .10 * rng.normal())
        v = 1 + .20 * (grain - .5) + .07 * fine + .07 * noise(w, h, 5, 2)
        a = base * v[..., None]
        if worn:                                 # fine scratches along the walk
            s = np.zeros((h, w))
            for _ in range(50):
                x0, y0, l = rng.integers(0, w - 300), rng.integers(4, h - 4), rng.integers(50, 300)
                s[y0, x0:x0 + l] = rng.uniform(.03, .10)
            a += s[..., None]
        put(a, r)
    for k, r in enumerate(SLABS):                # slate with pale veins
        w, h = r[2:]
        a = np.array((.43, .44, .45)) * (1 + .05 * noise(w, h, 9, 5) + .05 * noise(w, h, 40, 20) + .06 * noise(w, h, 250, 124))[..., None] * (1 + .10 * rng.normal())
        if k % 3 == 0:
            vein = np.exp(-np.abs(noise(w, h, 5, 3)) * 46)
            a += vein[..., None] * .10
        put(a, r)

    def weave(a):
        h, w = a.shape[:2]
        x, y = np.arange(w)[None], np.arange(h)[:, None]
        return a * (.86 + .14 * np.where((x // 3 + y // 3) % 2, np.sin(x * math.pi / 3) ** 2, np.sin(y * math.pi / 3) ** 2) + .05 * noise(w, h, 256, 500))[..., None]
    C4 = [np.array(c) for c in ((.055, .135, .250), (.62, .56, .44), (.46, .20, .085), (.055, .215, .205), (.20, .17, .15))]
    for k, r in enumerate(CLOTHS):               # four hangings, each from another loom: waves, fields seen from above, a thread for each voyage, a sun behind dust
        w, h = r[2:]
        x, y = np.meshgrid(np.arange(w) / w, np.arange(h) / h)
        if k == 0:
            i = np.floor((y * 15 + .55 * np.sin(x * 7 + y * 3) * np.sin(y * 4 + 1))).astype(int)
            a = np.stack(C4)[np.array([0, 3, 0, 1, 0, 4, 3, 0, 2, 0, 3, 0, 0, 1, 3, 0, 4, 0, 0, 3])[np.clip(i + 1, 0, 19)]]
        elif k == 1:
            a = np.zeros((h, w, 3))
            todo = [(0, 0, w, h)]
            while todo:
                x0, y0, x1, y1 = todo.pop()
                if (x1 - x0) * (y1 - y0) > 42000 and min(x1 - x0, y1 - y0) > 90:
                    c = rng.uniform(.33, .67)
                    if (x1 - x0) > (y1 - y0) * .8:
                        m = int(x0 + (x1 - x0) * c)
                        todo += [(x0, y0, m, y1), (m, y0, x1, y1)]
                    else:
                        m = int(y0 + (y1 - y0) * c)
                        todo += [(x0, y0, x1, m), (x0, m, x1, y1)]
                else:
                    a[y0:y1, x0:x1] = C4[1] * .7
                    col = C4[rng.choice(5, p=(.24, .20, .22, .20, .14))] * rng.uniform(.75, 1.15)
                    a[y0 + 5:y1 - 5, x0 + 5:x1 - 5] = col
                    if rng.random() < .5:
                        a[y0 + 5:y1 - 5:14, x0 + 5:x1 - 5] = col * 1.5
        elif k == 2:
            a = np.tile(C4[0] * .7, (h, w, 1))
            for j in range(41):
                c = (j + .5) / 41 * w
                line = c + 16 * np.sin(y[:, 0] * rng.uniform(2, 9) + rng.uniform(0, 6)) * y[:, 0]
                end = int(h * (1 if j % 9 else rng.uniform(.35, .8)))             # some of the threads end
                for yy in range(end):
                    q = int(np.clip(line[yy], 2, w - 4))
                    a[yy, q - 2:q + 3] = C4[(1, 2, 3, 1, 1)[j % 5]]
        else:
            d = np.hypot(x - .5, (y - .36) * h / w)
            a = np.where((d < .30)[..., None], C4[2] * 1.5, C4[4] * .8)
            a = np.where(((d > .30) & (d < .33))[..., None], C4[1], a)
            band = np.sin(y * 60 + 1.5 * np.sin(x * 5)) > .55 - y
            a = np.where(band[..., None] & (y > .30)[..., None], C4[0], a)
        put(weave(a), r)
    for k, r in enumerate(CHILD):                # what the school thinks that the ship looks like
        w, h = r[2:]
        im = Image.new("RGB", (w, h), ((236, 232, 220), (228, 232, 236), (238, 228, 206), (232, 232, 228))[k % 4])
        d = ImageDraw.Draw(im)
        j = lambda p, s=5: [(x + rng.uniform(-s, s), y + rng.uniform(-s, s)) for x, y in p]     # noqa: E731
        pen = [(34, 84, 170), (206, 70, 40), (40, 130, 70), (236, 170, 30), (70, 50, 90), (30, 30, 34)]
        if k == 0:                               # the ship: a flower with a tail
            for a in range(6):
                t = a * math.tau / 6
                c = (170 + 70 * math.cos(t), 180 + 70 * math.sin(t))
                d.ellipse((c[0] - 42, c[1] - 42, c[0] + 42, c[1] + 42), outline=pen[0], width=6)
            d.ellipse((130, 140, 210, 220), fill=pen[3])
            d.line(j([(250, 180), (330, 184), (430, 178)]), fill=pen[5], width=9)
            d.line(j([(430, 178), (480, 150)]), fill=pen[1], width=8)
            d.line(j([(430, 178), (480, 206)]), fill=pen[1], width=8)
        elif k == 1:                             # mother in the engine room
            d.ellipse((200, 60, 270, 130), outline=pen[5], width=5)
            d.line(j([(235, 130), (235, 240), (200, 320)]), fill=pen[5], width=6)
            d.line(j([(235, 240), (272, 320)]), fill=pen[5], width=6)
            d.line(j([(170, 190), (235, 160), (330, 120)]), fill=pen[5], width=6)
            d.rectangle((330, 60, 460, 330), outline=pen[0], width=8)
            for y0 in (100, 160, 220, 280):
                d.ellipse((360, y0 - 16, 430, y0 + 16), fill=pen[1])
            d.text((28, 22), "MAMA FIXES IT", font=font(hand, 34), fill=pen[4])
        elif k == 2:                             # a tree that fills the sheet
            d.line(j([(245, 360), (240, 250), (250, 170)]), fill=(110, 70, 40), width=22)
            for _ in range(90):
                x0, y0 = 245 + rng.normal() * 90, 120 + rng.normal() * 46
                d.ellipse((x0 - 15, y0 - 11, x0 + 15, y0 + 11), fill=(int(rng.integers(40, 90)), int(rng.integers(120, 170)), 60))
            d.text((300, 300), "my spot", font=font(hand, 40), fill=pen[1])
        elif k == 3:                             # everybody on the ship, as far as the sheet reaches
            for q in range(48):
                x0, y0 = 34 + 56 * (q % 8), 30 + 56 * (q // 8)
                d.ellipse((x0, y0, x0 + 26, y0 + 26), fill=pen[q * 5 % 6])
                d.line(j([(x0 + 13, y0 + 26), (x0 + 13, y0 + 46)], 2), fill=pen[q * 5 % 6], width=5)
        elif k == 4:                             # a sound that nobody else hears
            for q in range(7):
                d.arc((230 - 34 * q, 180 - 26 * q, 260 + 34 * q, 200 + 26 * q), 200 + 9 * q, 520 - 14 * q, fill=pen[4], width=6)
            d.ellipse((234, 180, 256, 200), fill=pen[3])
        elif k == 5:                             # the night sky, with the sheet blackened to its edges
            d.rectangle((8, 8, w - 8, h - 8), fill=(26, 26, 46))
            for _ in range(40):
                x0, y0 = rng.integers(20, w - 20), rng.integers(20, h - 20)
                d.line([(x0 - 7, y0), (x0 + 7, y0)], fill=(240, 220, 120), width=3)
                d.line([(x0, y0 - 7), (x0, y0 + 7)], fill=(240, 220, 120), width=3)
            d.ellipse((330, 50, 430, 150), fill=(230, 226, 210))
        elif k == 6:                             # a house with a door, by somebody who has never lived in one
            d.rectangle(j([(120, 150), (360, 330)], 3)[0] + (360, 330), outline=pen[1], width=8)
            d.line(j([(105, 155), (240, 50), (375, 155)]), fill=pen[1], width=8)
            d.ellipse((200, 210, 280, 330), outline=pen[0], width=7)
            d.text((130, 336), "a house (Opa says)", font=font(hand, 26), fill=pen[5])
        else:                                    # a cat
            d.ellipse((130, 130, 330, 300), fill=(90, 90, 96))
            d.polygon([(150, 160), (160, 70), (215, 135)], fill=(90, 90, 96))
            d.polygon([(310, 160), (300, 70), (245, 135)], fill=(90, 90, 96))
            for x0 in (195, 265):
                d.ellipse((x0 - 12, 185, x0 + 12, 215), fill=(240, 200, 60))
            d.text((150, 318), "We need a CAT", font=font(hand, 38), fill=pen[1])
        sheet.paste(im, r[:2])

    def paper(r, c=(232, 230, 222)):
        a = np.array(c) / 255 * (1 + .010 * noise(r[2], r[3], 60, 60))[..., None]
        put(a, r)
        return ImageDraw.Draw(sheet)
    d = paper(MENU, (40, 46, 44))                # the galley's slate
    x0, y0 = MENU[:2]
    chalk = (226, 226, 214)
    d.text((x0 + 60, y0 + 50), "Today", font=font(script, 92), fill=chalk)
    for k, (t, c) in enumerate((("lentils, as on Tuesday", chalk), ("lentils with a lot of", chalk), ("   garlic (try them!)", (236, 190, 90)), ("bread from 05:00", chalk), ("apples: 1 each, please", chalk))):
        d.text((x0 + 64, y0 + 230 + 92 * k), t, font=font(hand, 62), fill=c)
    d.line([(x0 + 60, y0 + 720), (x0 + 690, y0 + 712)], fill=chalk, width=5)
    d.text((x0 + 64, y0 + 750), "Who has the big ladle?", font=font(script, 46), fill=(232, 130, 100))
    d.text((x0 + 64, y0 + 836), "It is NOT funny any more.", font=font(script, 42), fill=(232, 130, 100))
    d = paper(ROTA)                              # who waters, and what came of it
    x0, y0 = ROTA[:2]
    d.text((x0 + 40, y0 + 30), "Who waters this week", font=font(script, 48), fill=(30, 34, 70))
    for k, (day, who, note) in enumerate((("Mon", "Anton", ""), ("Tue", "Anton", ""), ("Wed", "Ruiz", "forgot"), ("Thu", "Anton", ""), ("Fri", "Anton", "AGAIN?"), ("Sat", "the school", "too much!"), ("Sun", "nobody!", "please"))):
        y = y0 + 130 + 78 * k
        d.line([(x0 + 36, y + 66), (x0 + 580, y + 66)], fill=(150, 150, 146), width=2)
        d.text((x0 + 44, y), day, font=font(print_, 42), fill=(40, 40, 44))
        d.text((x0 + 160, y - 4), who, font=font(hand, 52), fill=(30, 34, 70))
        d.text((x0 + 424, y + 6), note, font=font(hand, 38), fill=(160, 30, 24))
    d.text((x0 + 40, y0 + 710), "The gray one is not dead yet.", font=font(script, 36), fill=(30, 90, 50))
    d = paper(LOST, (236, 226, 190))
    x0, y0 = LOST[:2]
    d.multiline_text((x0 + 34, y0 + 36), "Wanted: somebody who\ncan sing bass and is off\nduty on Thursdays.\nCan't sing? Come anyway.", font=font(script, 42), fill=(36, 34, 60), spacing=10)
    d = paper(CHOIR)
    x0, y0 = CHOIR[:2]
    d.multiline_text((x0 + 30, y0 + 30), "For Ines and Tobias.\nFriday, after the evening\nwatch, by the big window.\n\nBring nothing.", font=font(script, 41), fill=(30, 30, 34), spacing=12)
    d = paper(WATERED, (220, 232, 222))
    x0, y0 = WATERED[:2]
    d.multiline_text((x0 + 30, y0 + 40), "These have had\nENOUGH water.\nThree of you asked.", font=font(hand, 66), fill=(20, 90, 50), spacing=14)
    d = paper(SCORE)                             # a page of music
    x0, y0 = SCORE[:2]
    for q in range(8):
        y = y0 + 70 + 100 * q
        for l in range(5):
            d.line([(x0 + 40, y + 11 * l), (x0 + 600, y + 11 * l)], fill=(70, 70, 70), width=2)
        x, v = x0 + 70, 3.
        while x < x0 + 585:
            v = float(np.clip(v + rng.normal() * 1.5, -1, 8))
            yy = y + 5.5 * v
            d.ellipse((x - 8, yy - 6, x + 8, yy + 6), fill=(24, 24, 26))
            d.line([(x + 7, yy), (x + 7, yy - 40)], fill=(24, 24, 26), width=3)
            x += int(rng.integers(26, 54))
    d.text((x0 + 380, y0 + 20), "slower!", font=font(hand, 40), fill=(170, 30, 24))
    d = paper(CHALK, (34, 48, 46))               # the school's board: today's question
    x0, y0 = CHALK[:2]
    d.text((x0 + 70, y0 + 46), "Two ships leave. One is faster.", font=font(script, 74), fill=chalk)
    d.text((x0 + 70, y0 + 160), "Who decides which one waits?", font=font(script, 74), fill=(236, 200, 110))
    d.line([(x0 + 120, y0 + 420), (x0 + 1000, y0 + 420)], fill=chalk, width=5)
    for q in range(9):
        d.line([(x0 + 120 + 110 * q, y0 + 406), (x0 + 120 + 110 * q, y0 + 434)], fill=chalk, width=4)
        d.text((x0 + 108 + 110 * q, y0 + 440), str(q), font=font(hand, 44), fill=chalk)
    d.line([(x0 + 120, y0 + 400), (x0 + 780, y0 + 330)], fill=(120, 190, 230), width=6)
    d.line([(x0 + 120, y0 + 400), (x0 + 560, y0 + 300)], fill=(236, 130, 90), width=6)
    for q, (t, c) in enumerate((("the slow one. it is its turn", (160, 210, 170)), ("whoever has sick people", (236, 190, 200)), ("ask them??", chalk), ("nobody waits", (236, 130, 90)))):
        d.text((x0 + 1110 + 30 * (q % 2), y0 + 330 + 96 * q), t, font=font(hand, 58), fill=c)
    sheet.save(path, quality=92)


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
import interior_kit as kit  # noqa: E402
import layers  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from interior_kit import T3, Matrix, Vector, X, Y, Z, block, clip, convex, empty, facing, finish, flat_at, loft, pivot, revolve, rounded, smooth, sweep  # noqa: E402, F401

OUT = os.environ.get("HALLS_OUT", HERE)
SHIP_AT = Vector((0, -73.8, 2.6))
H, A, B = 6.0, 29.5, 8.0                         # ceiling, where the window bays begin, half the width
GARDEN = 8.7                                     # stone from here to there, boards beyond
rnd = random.Random(8)

home.begin("CommonResolveCommons")
layers.begin(20, stop=False)                     # a room seen from up close, but 67 m long: what is large and seen from its far end stands 2.5 mm clear
LATCH = home.latch
home.latch = lambda b, q: LATCH(b, q @ T3(0, 0, .0012))     # noqa: E731
root, lamps, LINEN, WOOL = home.root, home.lamps, home.LINEN, home.WOOL


def oak(name, color, rough=.45):
    m = kit.material(name, color, 0, rough)
    home.materials.dress(m, "brushed", color, rough, 0, .5)
    return kit.add(m)


WOOD = home.WOOD = oak("Oak", (.150, .082, .042))                       # this room is oak: lighter than the wood in the officers' rooms
VARNISH = oak("Varnished wood", (.120, .036, .012), .22)


def box(bm, m, size, mat, bevel=0):
    """A plain box without a round of Blender's own operators, which grow slower with everything that the mesh already holds."""
    m = m if isinstance(m, Matrix) else Matrix.Translation(m)
    v = [bm.verts.new(m @ Vector((x * size[0] / 2, y * size[1] / 2, z * size[2] / 2))) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    for c in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([v[i] for i in c]).material_index = mat


pic = os.path.join(tempfile.gettempdir(), "common_resolve_commons.jpg")
subprocess.run(["python", os.path.abspath(__file__), pic], check=True)
IMG = bpy.data.images.load(pic)


def printed(name, rough):
    k = kit.add(kit.material(name, (.5, .5, .5), 0, rough))
    kit.picture(k, IMG, "Base Color")
    return k


SHEETS, FLOOR_ = printed("Display commons papers", .8), printed("Display commons floor", .46)           # drawn UVs; neither glows
WATER = kit.add(kit.material("Water", (.010, .030, .034), 0, .03, 0, .55))
MOSS = kit.add(kit.material("Moss", (.022, .042, .010), 0, .97))


def bed_soil():
    """The soil of plants/soil, one meter to the tile."""
    import json
    import struct
    with open(os.path.join(HERE, "..", "plants", "soil", "soil.glb"), "rb") as f:
        n = struct.unpack("<I", f.read(20)[12:16])[0]
        j = json.loads(f.read(n))
        f.read(8)
        data = f.read()
    m = kit.material("Garden soil", (.020, .0135, .009), 0, .98)
    nodes, links, bsdf = m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]
    tex = {}
    for im in j["images"]:
        v = j["bufferViews"][im["bufferView"]]
        path = os.path.join(tempfile.mkdtemp(), im["name"] + ".jpg")
        with open(path, "wb") as f:
            f.write(data[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])
        q = tex[im["name"].split("_")[-1]] = nodes.new("ShaderNodeTexImage")
        q.image = bpy.data.images.load(path)
        q.image.pack()
    for k in ("orm", "normal"):
        tex[k].image.colorspace_settings.name = "Non-Color"
    links.new(tex["color"].outputs["Color"], bsdf.inputs["Base Color"])
    part, bump = nodes.new("ShaderNodeSeparateColor"), nodes.new("ShaderNodeNormalMap")
    links.new(tex["orm"].outputs["Color"], part.inputs["Color"])
    links.new(part.outputs["Green"], bsdf.inputs["Roughness"])
    links.new(tex["normal"].outputs["Color"], bump.inputs["Color"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return kit.add(m)


EARTH = bed_soil()
BARK = [kit.add(kit.material("Mulch " + n, c, 0, .95)) for n, c in (("dark", (.032, .019, .011)), ("pale", (.085, .052, .030)))]
STONE = kit.add(kit.material("Bed stone", (.085, .088, .090), 0, .75))
IVORY = kit.add(kit.material("Piano keys", (.72, .70, .64), 0, .25))
FLAMES = [kit.add(kit.material("Glaze " + n, c, 0, r)) for n, c, r in (("ocher", (.36, .17, .035), .35), ("red", (.24, .035, .020), .30), ("green", (.045, .11, .050), .28), ("white", (.60, .58, .52), .30), ("ash", (.19, .18, .165), .5),
                                                                       ("night", (.018, .032, .085), .22), ("clay", (.25, .105, .055), .8), ("tin", (.38, .39, .40), .35))]
COFFEE = kit.add(kit.material("Coffee", (.022, .010, .005), 0, .10))
SOUP = kit.add(kit.material("Lentils", (.10, .045, .012), 0, .55))
CRUST = kit.add(kit.material("Bread", (.20, .085, .028), 0, .85))
FRUIT = kit.add(kit.material("Apples", (.30, .060, .022), 0, .35))


def drawn(bm, pts, rect, mat=None, flip=False):
    """A flat face with a piece of the sheet on it; pts from its lower left corner round."""
    lay = bm.loops.layers.uv.verify()
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    f.material_index = SHEETS if mat is None else mat
    uv = ((0, 0), (1, 0), (1, 1), (0, 1)) if not flip else ((1, 1), (0, 1), (0, 0), (1, 0))
    for l, (u, v) in zip(f.loops, uv):
        l[lay].uv = (rect[0] + 3 + (rect[2] - 6) * u) / SHEET[0], 1 - (rect[1] + rect[3] - 3 - (rect[3] - 6) * v) / SHEET[1]
    return f


def paper(bm, m, w, rect, pins=True, lift=.0035, turn=0, back=False):
    h = w * rect[3] / rect[2]
    q = m @ kit.RZ(turn)
    drawn(bm, [q @ Vector((x * w / 2, y * h / 2, lift)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], rect)
    if back:
        drawn(bm, [q @ Vector((x * w / 2, y * h / 2, lift - .0012)) for x, y in ((1, -1), (-1, -1), (-1, 1), (1, 1))], (rect[0] + 4, rect[1] + 4, 8, 8))
    if pins:
        for s in (-1, 1):
            revolve(bm, [(.009, 0), (.009, .005), (.007, .007), (0, .007)], kit.BRONZE, q @ T3(s * (w / 2 - .02), h / 2 - .02, lift), 16, closed=False)


S = home.Bent([(A, B), (A, -B), (-A, -B), (-A, B)], 0, H, kit.profile(H, "BLUE"), [dict(at=(0, -B), w=1.80, z0=0, z1=2.25), dict(at=(A, 0), w=15.4, z0=0, z1=5.50), dict(at=(-A, 0), w=15.4, z0=0, z1=5.50)], convex=.20, runner=False, seams=1.5, parts=((-A, A, -B, B),))
S.build("Room")
S.collide("Room")
wall = lambda x, y, up: S.at(x, y) @ facing((0, 0, up), -Y)     # noqa: E731

# ================================================================ the two window bays: the room goes on to the ship's own skin, and the glass is as tall as the room
SKIN, LINER, MID = 32.44, 31.86, 31.9            # balls round the ship's middle deck: where the glass sits, and the wall round it
CUTS = (0, 3.75, 7.5, 11.25, 15)
ROWS = ((.50, 3.10, .55, 2.75), (3.10, 5.80, 3.45, 5.65))                         # a cell from, to; its opening from, to


def hull(s, psi, z, l=0.0, ball=LINER):
    """s: 1 port, -1 starboard. psi: degrees from straight abeam, aft is +. l: into the room."""
    r = math.sqrt((ball - l) ** 2 - (z + 2.6) ** 2)
    a = math.radians(psi)
    return Vector((s * r * math.cos(a), r * math.sin(a), z))


for s, who in ((1, "Port"), (-1, "Starboard")):
    b = bmesh.new()
    for (c0, c1, z0, z1) in ROWS:
        ring_ = math.sqrt(33 ** 2 - (4.1 if z0 < 1 else 7.3) ** 2)
        for k in range(8):
            lo, hi = -15 + 3.75 * k, -11.25 + 3.75 * k
            mid = (math.floor((lo + 15) / 15) * 15 - 7.5) + math.degrees((-3.18, -1.06, 1.06, 3.18)[k % 4] / ring_)
            half = .92 / ring_ * MID
            at = lambda u, v, l, ball=LINER, mid=mid: hull(s, mid + s * math.degrees(u / MID), v, l, ball)     # noqa: E731
            flat = lambda g: kit.ring_of(lambda u, v, l: (u, v), -half, half, z0, z1, g, 0, .20, 5, 2)     # noqa: E731
            base = flat(0)
            um, vm = 0, (z0 + z1) / 2
            e0, e1 = sorted(s * math.radians(q - mid) * MID for q in (lo, hi))
            cell = []
            for u, v in base:                    # each point of the opening goes straight out to the edge of its cell
                du, dv = u - um, v - vm
                t = min(((e1 if du > 0 else e0) / du) if abs(du) > 1e-6 else 9, ((c1 if dv > 0 else c0) - vm) / dv if abs(dv) > 1e-6 else 9)
                cell.append((du * t, vm + dv * t))
            rows = [[at(u, v, 0) for u, v in cell]]
            for cu, cv in ((e0, c0), (e1, c0), (e1, c1), (e0, c1)):              # the corner that lies between the last point on one edge and the first on the next
                i = min((i for i in range(len(cell)) if (abs(cell[i][0] - cu) < 1e-6) != (abs(cell[(i + 1) % len(cell)][0] - cu) < 1e-6) or (abs(cell[i][1] - cv) < 1e-6) != (abs(cell[(i + 1) % len(cell)][1] - cv) < 1e-6)),
                        key=lambda i: max(math.hypot(cell[q][0] - cu, cell[q][1] - cv) for q in (i, (i + 1) % len(cell))))
                for l, m, way in ((0, kit.PALE, -s), (-.04, kit.SHADE, s)):
                    f = b.faces.new([b.verts.new(at(*q, l)) for q in (cell[i], (cu, cv), cell[(i + 1) % len(cell)])])
                    f.material_index = m
                    f.normal_update()
                    if f.normal.dot(Vector((way, 0, 0))) < 0:
                        f.normal_flip()
            loft(b, [[at(u, v, -.04) for u, v in flat(.055)], [at(u, v, -.04) for u, v in cell]], kit.SHADE, cap=False)           # the back of the wall round the glass
            for g, l in ((.050, 0), (.046, .010), (.036, .014), (.010, .014), (.002, .008), (0, -.01)):
                rows.append([at(u, v, l) for u, v in flat(g)])
            rows += [[at(u, v, l, SKIN) for u, v in flat(0)] for l in (.30, .06, .0)] + [[at(u, v, 0, SKIN) for u, v in flat(.14)]]
            loft(b, rows, lambda i, _: (kit.PALE, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.SHADE, kit.SHADE, kit.SHADE, kit.SHADE)[i], cap=False)
            for l in (.27, .04):
                loft(b, [[at(u, v, l + q, SKIN) for u, v in flat(g)] for g, q in ((.002, .022), (-.026, .022), (-.030, .018), (-.030, -.018), (-.026, -.022), (.002, -.022))], kit.DARK, cap=False)
                b.faces.new([b.verts.new(at(u, v, l, SKIN)) for u, v in flat(-.024)]).material_index = kit.GLASS
    finish(b, f"Window_{who}_Frames", recalc=False)
    b = bmesh.new()
    N = 40
    arc = lambda z, l=0.0: [hull(s, -15 + 30 * i / N, z, l) for i in range(N + 1)]     # noqa: E731
    clamp = lambda pts: [Vector((p.x, max(-B + .01, min(B - .01, p.y)), p.z)) for p in pts]     # noqa: E731
    strip = lambda rows, mats: [b.faces.new([b.verts.new(q) for q in ((u[i], u[i + 1], v[i + 1], v[i]) if s > 0 else (u[i], v[i], v[i + 1], u[i + 1]))]).__setattr__("material_index", m) for u, v, m in zip(rows, rows[1:], mats) for i in range(N)]     # noqa: E731
    inner = lambda z: clamp([Vector((s * (A - .05), p.y * 1.1, z)) for p in arc(z)])     # noqa: B023, E731
    strip([arc(.52, -.02), arc(0, -.02)], [kit.BLUE])
    strip([inner(5.80), arc(5.80, -.05)], [kit.PALE])
    strip([arc(.0035, -.03), inner(.0035)], [kit.DARK])                            # what lies under the boards
    top = []                                     # one bench follows the glass from end to end
    for l, z, m in ((.0, .470, None), (.50, .470, WOOD), (.515, .455, WOOD), (.515, .425, WOOD), (.50, .410, WOOD), (.44, .410, WOOD), (.44, .100, kit.PALE), (.40, .060, kit.SHADE), (.40, 0, kit.DARK)):
        top.append([Vector((p.x, p.y, z)) for p in (hull(s, -14.0 + 28 * i / N, .47, l) for i in range(N + 1))])
    strip(top, [WOOD, WOOD, WOOD, WOOD, WOOD, kit.PALE, kit.SHADE, kit.DARK])
    for k in range(9):                           # ribs under it, and cushions between them
        M = hull(s, -13.9 + 3.475 * k, .25, .46)
        d = Vector((-M.x, -M.y, 0)).normalized()
        rounded(b, Matrix.Translation(M) @ kit.RZ(math.degrees(math.atan2(d.y, d.x))), (.030, .045, .32), kit.BRONZE, .006, 2)
    for k in range(8):
        if k in (2, 5):
            continue
        M = hull(s, -12.16 + 3.475 * k, .478, .27)
        kit.cushion(b, Matrix.Translation(M) @ kit.RZ(math.degrees(math.atan2(M.y, M.x)) + 90), 1.80, .42, .070, kit.CLOTH if k % 3 else WOOL, .02, k, 22, 12, .24)
    for y in (-1, 1):                            # the sides of the bay, and its floor and ceiling up to the glass
        zs = np.linspace(0, 5.80, 9)             # they open toward the glass, past the last window
        for z0, z1 in zip(zs, zs[1:]):
            side = [Vector((s * (A - .05), y * (B - .01), z)) for z in (z0, z1)] + [hull(s, y * 15, z, -.05) for z in (z1, z0)]
            f = b.faces.new([b.verts.new(p) for p in (side if s * y > 0 else side[::-1])])
            f.material_index = kit.PALE
    for z0, w_, d_, m in ((0, .40, .26, kit.SHADE), ):                            # the frame of the hull that the bay begins with
        rows = []
        path = [(y, z) for y, z in ((-7.72, .004), (-7.72, 4.9), (-7.55, 5.25), (-7.2, 5.44), (-6.8, 5.50), (6.8, 5.50), (7.2, 5.44), (7.55, 5.25), (7.72, 4.9), (7.72, .004))]
        for i, (y, z) in enumerate(path):
            p0, p1 = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
            t = Vector((0, p1[0] - p0[0], p1[1] - p0[1])).normalized()
            n = Vector((0, t.z, -t.y))           # into the room
            c = Vector((s * (A - .02), y, z))
            rows.append([c + X * u * w_ / 2 + n * v for u, v in ((-1, -.20), (1, -.20), (1, .05), (.94, .07), (-.94, .07), (-1, .05))])
        loft(b, rows, lambda i, k: (m, m, kit.BRONZE, WOOD, kit.BRONZE, m)[k])
    finish(b, "Window_" + who, recalc=False)
    for i in range(6):                           # collision: the bench and the glass in six straight pieces
        p, q = -15 + 5 * i, -10 + 5 * i
        convex(f"Collision_Window_{who}_{i + 1}", [hull(s, a, z, l) for a in (p, q) for z, l in ((0, .46), (.47, .5), (.47, -.3), (0, -.3))])
        convex(f"Collision_Window_{who}_{i + 7}", [hull(s, a, z, l) for a in (p, q) for z, l in ((.47, .02), (5.8, .02), (5.8, -.5), (.47, -.5))])
    block(f"Collision_Bay_Floor_{who}", T3(s * 30.8, 0, -.1), (2.7, 2 * B, .2))
    block(f"Collision_Bay_Ceiling_{who}", T3(s * 30.8, 0, 5.90), (2.7, 2 * B, .2))

# ================================================================ the floor: slate under the garden, oak where one sits, worn pale where everybody walks
b = bmesh.new()


def walked(x, y):
    """How much a place is walked on, 0 to 1."""
    d = min(abs(y - 4.9) / 1.1, abs(y + 6.2) / 1.3 + max(0, abs(x) - 24) * .3, math.hypot(abs(x) - 9.6, y * .25) / 1.2, abs(abs(x) - 28.3) / .8 + .25)
    return math.exp(-d * d)


def tile(x0, x1, y0, y1, rect, z=.0125, along_x=True):
    g, e = .0016, .0030
    lay = b.loops.layers.uv.verify()
    top = [(x0 + g + e, y0 + g + e), (x1 - g - e, y0 + g + e), (x1 - g - e, y1 - g - e), (x0 + g + e, y1 - g - e)]
    low = [(x0 + g, y0 + g), (x1 - g, y0 + g), (x1 - g, y1 - g), (x0 + g, y1 - g)]
    T, L = [b.verts.new((*p, z)) for p in top], [b.verts.new((*p, z - .0060)) for p in low]
    turn = rnd.random() < .5
    for vs, uv in [(T, ((0, 0), (1, 0), (1, 1), (0, 1)))] + [((L[i], L[(i + 1) % 4], T[(i + 1) % 4], T[i]), ((.02, .02),) * 4) for i in range(4)]:
        f = b.faces.new(vs)
        f.material_index = FLOOR_
        for l, (u, v) in zip(f.loops, uv):
            if turn:
                u, v = 1 - u, 1 - v
            l[lay].uv = (rect[0] + 3 + (rect[2] - 6) * u) / SHEET[0], 1 - (rect[1] + rect[3] - 3 - (rect[3] - 6) * v) / SHEET[1]


for s in (1, -1):
    rows = 100
    for j in range(rows):
        y0 = -B + .036 + (2 * B - .072) * j / rows
        y1 = -B + .036 + (2 * B - .072) * (j + 1) / rows
        ym = (y0 + y1) / 2
        end = hull(1, 0, .02, .40).x
        end = math.sqrt(end ** 2 - ym ** 2) + .03                                 # boards end under the bench
        x = GARDEN - rnd.uniform(.3, 2.0)
        while x < end - .01:
            x1 = min(x + 2.4, end)
            a0 = max(x, GARDEN)
            if x1 - a0 > .05:
                cut = (x1 - a0) / 2.4
                pale = rnd.random() < walked((a0 + x1) / 2, ym) * .9
                r_ = BOARDS[rnd.randrange(8, 12) if pale else rnd.randrange(8)]
                o = rnd.uniform(0, 1 - cut)
                tile(*((a0, x1) if s > 0 else (-x1, -a0)), y0, y1, (r_[0] + r_[2] * o, r_[1], r_[2] * cut, r_[3]))
            x = x1
j, y = 0, -B + .036
while y < B - .05:                               # slate in courses of three widths
    d = (.60, .45, .75)[j % 3]
    y1 = min(y + d, B - .036)
    x = -GARDEN + .03 - (j % 2) * .5
    while x < GARDEN - .04:
        x1 = min(x + rnd.choice((.9, 1.2, 1.2, 1.5)), GARDEN - .03)
        if GARDEN - .03 - x1 < .3:
            x1 = GARDEN - .03
        a0 = max(x, -GARDEN + .03)
        if x1 - a0 > .05:
            r_ = SLABS[rnd.randrange(8)]
            tile(a0, x1, y, y1, (r_[0], r_[1], r_[2] * min(1, (x1 - a0) / 1.2), r_[3]))
        x = x1
    y, j = y1, j + 1
for s in (1, -1):
    box(b, (s * GARDEN, 0, .008), (.050, 2 * B - .07, .0145), kit.BRONZE, .002)
finish(b, "Floor", recalc=False)

# ================================================================ the ship's frames, faced with wood, and what fills the wall between two of them
RIBS = (-27, -21, -15, -9, -3, 3, 9, 15, 21, 27)
b = bmesh.new()
for x in RIBS:
    path = smooth([(-7.99, .03), (-7.99, 2.0), (-7.99, 4.0), (-7.90, 4.75), (-7.45, 5.38), (-6.6, 5.74), (-5.2, 5.84), (-2.6, 5.88), (0, 5.89)], 5)
    path = [tuple(p) for p in path] + [(-p[0], p[1]) for p in path[::-1][1:]]
    rows = []
    for i, (y, z) in enumerate(path):
        p0, p1 = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        t = Vector((0, p1[0] - p0[0], p1[1] - p0[1])).normalized()
        n = Vector((0, t.z, -t.y))
        deep = .20 + .10 * math.exp(-((abs(y) - 7.2) / .8) ** 2) * (z > 4.2)
        c = Vector((x, y, z))
        rows.append([c + X * u + n * v for u, v in ((-.15, -.10), (.15, -.10), (.15, deep - .035), (.138, deep - .022), (.118, deep - .022), (.118, deep - .004), (.110, deep), (-.110, deep), (-.118, deep - .004), (-.118, deep - .022), (-.138, deep - .022), (-.15, deep - .035))])
    loft(b, rows, lambda i, k: (kit.SHADE, kit.SHADE, kit.SHADE, kit.BRONZE, WOOD, WOOD, WOOD, WOOD, WOOD, kit.BRONZE, kit.SHADE, kit.SHADE)[k])
    for s in (1, -1):
        rounded(b, T3(x, s * 7.86, .07), (.36, .34, .14), kit.DARK, .012, 3)
finish(b, "Frames")
for x in RIBS:
    for s in (1, -1):
        block(kit.count("Collision_Frame"), T3(x, s * 7.86, 2.5), (.30, .34, 5.0))
b = bmesh.new()
BAYS = [(x + 3, s) for s in (-1, 1) for x in RIBS[:-1]]
for x, s in BAYS:                                # above a shelf of wood: slats that swallow the noise of a hundred people
    F = S.at(x, s * B)
    box(b, F @ T3(0, -.016, 4.29), (5.56, .012, 2.12), kit.DARK)
    for k in range(38):
        box(b, F @ T3(-2.73 + 5.46 * k / 37, -.046, 4.29), (.062, .044, 2.14), WOOD, 0)
    rounded(b, F @ T3(0, -.075, 3.19), (5.66, .15, .050), WOOD, .010, 2)
    rounded(b, F @ T3(0, -.060, 5.385), (5.66, .12, .030), WOOD, .008, 2)
    rounded(b, F @ T3(0, -.120, 3.222), (5.50, .030, .018), kit.LIT, .004, 2)       # light from behind its edge, upward
    rounded(b, F @ T3(0, -.143, 3.230), (5.56, .012, .060), WOOD, .003, 1)
finish(b, "WallSlats")
b = bmesh.new()                                  # round pools of light in the ceiling instead of lines
POOLS = [(x + 3, y) for x in RIBS[:-1] for y in (-3.3, 3.3)]
for x, y in POOLS:
    revolve(b, [(.78, -.03), (.78, .050), (.760, .070), (.700, .070), (.690, .060), (.690, .030), (.30, .022), (0, .020)], [kit.SHADE, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.SHADE, kit.LIT, kit.LIT], T3(x, y, H - .02) @ Matrix.Rotation(math.pi, 4, "X"), 56, closed=False)
finish(b, "CeilingPools")


def canopy(name, x, y, w, d, z=3.05):
    """A lower ceiling of wooden slats over a group of tables, hung from the big one, with lamps between its slats."""
    b = bmesh.new()
    n = round(d / .17)
    for k in range(n + 1):
        box(b, (x, y - d / 2 + d * k / n, z + .06 + .05 * math.cos((k / n - .5) * math.pi)), (w, .030, .120), WOOD, 0)
    for s in (-1, -.34, .34, 1):
        rounded(b, T3(x + s * (w / 2 - .35), y, z + .195), (.060, d + .10, .050), kit.SHADE, .010, 2)
        for t in (1, -1):
            sweep(b, [Vector((x + s * (w / 2 - .35), y + t * (d / 2 - .25), z + .21)), Vector((x + s * (w / 2 - .35), y + t * (d / 2 - .25), H - .02))], .009, kit.BRONZE, 8)
    spots = []
    m = max(2, round(w / 2.0))
    for k in range(m):
        for t in ((0,) if d < 3.4 else (-.25, .25)):
            p = Vector((x - w / 2 + w * (k + .5) / m, y + t * d, z + .02))
            revolve(b, [(0, .16), (.030, .16), (.060, .10), (.085, .0), (.088, -.012), (.080, -.014), (.074, -.006), (.030, .004), (0, .005)], [kit.SHADE, kit.SHADE, kit.SHADE, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.LIT, kit.LIT], Matrix.Translation(p), 28, closed=False)
            spots.append((p - Z * .016, Vector((p.x, p.y, .74)), 95))
    finish(b, name)
    return spots


# ================================================================ things that stand here many times
def chair(bm):
    """A chair of bent wood on a steel frame, light enough for a child to drag across the floor."""
    for s in (1, -1):
        sweep(bm, smooth([Vector(p) for p in ((s * .195, -.20, .010), (s * .190, -.185, .24), (s * .185, -.17, .408), (s * .185, 0, .414), (s * .185, .17, .420), (s * .180, .222, .62), (s * .170, .255, .80))], 2), .0105, kit.SHADE, 7)
        sweep(bm, smooth([Vector(p) for p in ((s * .195, .235, .010), (s * .190, .20, .24), (s * .185, .165, .414))], 2), .0105, kit.SHADE, 7)
        for y in (-.20, .235):
            revolve(bm, [(0, 0), (.014, 0), (.016, .004), (.016, .020), (.012, .024)], kit.DARK, T3(s * .195, y), 8, closed=False)
    sweep(bm, [Vector((-.185, -.02, .412)), Vector((.185, -.02, .412))], .009, kit.SHADE, 6)
    for rows, flip in ((([(x, y, .446 - .014 * math.cos(x / .21 * 1.3) + (.010 * ((y + .2) / .1) ** 2 if y < -.2 else 0) * -1) for x in np.linspace(-.215, .215, 6)] for y in (-.235, -.215, -.17, -.05, .08, .19)), 0),
                       (([(x, .222 + .030 * (1 - (x / .2) ** 2) + .11 * (z - .62), z) for x in np.linspace(-.200, .200, 6)] for z in (.62, .635, .70, .77, .795)), 1)):
        kit.cloth(bm, [[Vector(p) for p in r] for r in rows], .013, WOOD, .5)


def long_bench(bm, w=2.3):
    rounded(bm, T3(0, 0, .440), (w, .30, .034), WOOD, .010, 2)
    for s in (1, -1):
        rounded(bm, T3(s * (w / 2 - .28), 0, .215), (.060, .22, .41), kit.SHADE, .016, 3)
        rounded(bm, T3(s * (w / 2 - .28), 0, .010), (.10, .32, .020), kit.DARK, .006, 2)
    rounded(bm, T3(0, 0, .25), (w - .60, .030, .050), kit.SHADE, .008, 2)


def stool(bm, h=.44):
    rounded(bm, T3(0, 0, h - .016), (.34, .27, .032), WOOD, .012, 2)
    for x, y in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        sweep(bm, [Vector((x * .115, y * .085, h - .03)), Vector((x * .150, y * .115, .006))], .012, WOOD, 10)


CUP_FORMS = []


def cup_form(k):
    """One of the two dozen ways in which somebody's grandmother made a cup."""
    r = random.Random(k * 7 + 3)
    R_, h = r.uniform(.033, .046), r.uniform(.070, .108)
    waist, foot, lip, fat = r.uniform(.82, 1.10), r.uniform(.62, .96), r.uniform(.96, 1.12), r.uniform(.003, .0055)
    kind = ("ring", "ring", "ear", "square", "none", "ring")[k % 6]

    def make(bm, m, mat, band=None, under=False):
        ps = [(R_ * foot * .86, 0), (R_ * foot, .003), (R_ * waist, h * .55), (R_ * (waist + lip) / 2, h * .8), (R_ * lip, h), (R_ * lip - fat * 1.4, h - .002), (R_ * waist - fat * 1.5, h * .5), (R_ * foot * .7, .010), (0, .009)]
        mats = [mat] * 8
        if band is not None:
            mats[2], mats[3] = band, band
        revolve(bm, ps, mats, m, 12, closed=False)
        if under:                                # only a cup that somebody lifts or turns shows its foot
            revolve(bm, [(0, .0008), (R_ * foot * .86, 0)], mat, m, 12, closed=False)
        x = R_ * waist * .97
        path = {"ring": ((x, .78), (x + .020, .84), (x + .030, .58), (x + .020, .30), (x - .002, .30)), "ear": ((x, .90), (x + .024, .98), (x + .034, .80), (x + .018, .52), (x - .002, .40)), "square": ((x, .80), (x + .026, .80), (x + .026, .34), (x - .002, .34))}.get(kind)
        if path:
            sweep(bm, smooth([m @ Vector((u, 0, v * h)) for u, v in path], 2), .0042, mat, 5)
        return h
    return make


CUP_FORMS += [cup_form(k) for k in range(24)]
GLAZES = [kit.PEARL, kit.BLUE, kit.TEAL, *FLAMES, *FLAMES]


def a_cup(bm, m, seed, drink=None, under=False):
    r = random.Random(seed)
    k = r.randrange(24)
    g = r.choice(GLAZES)
    h = CUP_FORMS[k](bm, m, g, r.choice((None, None, r.choice(GLAZES))), under)
    if drink is not None:
        q = random.Random(k * 7 + 3).uniform(.033, .046)
        revolve(bm, [(q * .80, h * .62), (0, h * .622)], drink, m, 12, closed=False)
    return h


def plate_(bm, m, r=.125, mat=None, food=None):
    revolve(bm, [(0, .002), (r * .6, .002), (r * .66, .005), (r, .018), (r, .0205), (r * .96, .020), (r * .62, .0085), (0, .0075)], kit.PEARL if mat is None else mat, m, 18, closed=False)
    if food is not None:
        revolve(bm, [(r * .58, .0084), (r * .5, .015), (r * .2, .019), (0, .019)], food, m, 12, closed=False)


def bowl(bm, m, mat=None, food=None, r=.075):
    revolve(bm, [(0, .002), (r * .5, .002), (r * .55, .008), (r * .9, .030), (r, .060), (r * .96, .061), (r * .84, .030), (r * .45, .011), (0, .010)], FLAMES[3] if mat is None else mat, m, 16, closed=False)
    if food is not None:
        revolve(bm, [(r * .93, .045), (0, .047)], food, m, 16, closed=False)


def spoon(bm, m, fork=False):
    sweep(bm, [m @ Vector(p) for p in ((0, -.085, .003), (0, -.02, .005), (0, .045, .003))], .0024, kit.BRONZE if fork else kit.SHADE, 6)
    kit.ball(bm, m @ T3(0, .065, .004), (.014 if not fork else .010, .022, .0028), kit.BRONZE if fork else kit.SHADE, 8)


def knife(bm, m):
    rounded(bm, m @ T3(0, -.045, .004), (.014, .085, .007), WOOD, .002, 1)
    rounded(bm, m @ T3(.001, .050, .0025), (.015, .11, .0018), kit.SHADE, .0006, 1)


def tray(bm, m, seed):
    """Somebody's meal on a tray: eaten, half eaten, or forgotten while they talked."""
    r = random.Random(seed)
    loft(bm, [[m @ Vector((x, y, z)) for x, y in kit.flat_ring(.42, .30, .030, g)] for g, z in ((-.016, .002), (0, .016), (0, .019), (-.004, .019), (-.018, .006))], kit.SHADE, cap=False)
    kit.field(bm, flat_at(m), kit.flat_ring(.42, .30, .030, -.018), kit.SHADE, .006, (), .5)
    eaten = r.random()
    bowl(bm, m @ T3(-.08, .02, .006), r.choice(FLAMES), SOUP if eaten > .35 else None)
    plate_(bm, m @ T3(.11, .05, .006), .070, r.choice((kit.PEARL, FLAMES[4])), CRUST if eaten > .6 else None)
    spoon(bm, m @ T3(.05, -.06, .006) @ kit.RZ(r.uniform(-25, 25)))
    a_cup(bm, m @ T3(.14, -.08, .006) @ kit.RZ(r.uniform(0, 360)), seed + 5, COFFEE if eaten > .3 else None)


NUM = [0]


def sit(x, y, a, form="Chair", make=chair, parent=None, mark=True, z=.0125):
    """A seat of that form; a: where its sitter looks, degrees from +X."""
    NUM[0] += 1
    M = T3(x, y, z) @ kit.RZ(a + 90)
    kit.place(f"{form}_{NUM[0]:02d}", kit.again(form, make), M, parent)
    block(f"Collision_{form}_{NUM[0]:02d}", M @ T3(0, .01, .30 if form == "Chair" else .22), (.44, .48, .60) if form == "Chair" else (.34, .28, .44), parent)
    if mark:
        kit.SEATS.append(((x, y, 0), Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)), parent))


def table(b, x, y, w, d, name, turn=0, feet=2, r=.08):
    home.board_(b, T3(x, y, .0125) @ kit.RZ(turn), w, d, .74, feet, name, r, WOOD)
    return lambda u, v, t=0: T3(x, y, .7530) @ kit.RZ(turn) @ T3(u, v) @ kit.RZ(t)


def round_table(b, x, y, r, name):
    M = T3(x, y, .0125)
    revolve(b, [(0, 0), (.30, 0), (.31, .008), (.30, .022), (.08, .050), (.055, .10), (.055, .62), (.10, .68), (r * .55, .70), (r * .55, .706)], [kit.DARK, kit.DARK, kit.SHADE] + [kit.SHADE] * 7, M, 40, closed=False)
    revolve(b, [(0, .706), (r - .03, .706), (r - .006, .712), (r, .722), (r, .742), (r - .004, .747), (r - .012, .747), (r - .016, .741), (0, .741)], [kit.SHADE, kit.SHADE, WOOD, WOOD, kit.BRONZE, kit.BRONZE, kit.BRONZE, WOOD], M, 64, closed=False)
    convex("Collision_" + name, [Vector((x + r * math.cos(t), y + r * math.sin(t), z)) for t in np.linspace(0, math.tau, 12, endpoint=False) for z in (.70, .76)])
    block("Collision_" + name + "_Foot", T3(x, y, .35), (.34, .34, .70))
    return lambda u, v, t=0: T3(x, y, .7540) @ T3(u, v) @ kit.RZ(t)


SPOTS = []
# ================================================================ to port: one eats
b = bmesh.new()
for j, y in enumerate((-4.9, -2.3)):             # two long tables: whoever comes alone sits down beside somebody
    on = table(b, 15.0, y, 7.2, .92, f"Table_Long_{j + 1}", 0, 3)
    for k in range(3):
        for s in (1, -1):
            NUM[0] += 1
            M = T3(12.6 + 2.4 * k, y + s * .80, .0125)
            kit.place(f"LongBench_{NUM[0]:02d}", kit.again("LongBench", long_bench), M)
            block(f"Collision_LongBench_{NUM[0]:02d}", M @ T3(0, 0, .23), (2.3, .30, .46))
            for u in (-.8, 0, .8):
                kit.SEATS.append(((12.6 + 2.4 * k + u, y + s * .80, 0), Vector((0, -s, 0)), None))
    for k in range(9):
        r_ = random.Random(k + 40 * j)
        if r_.random() < .55:
            s = r_.choice((1, -1))
            tray(b, on(-3.2 + .8 * k + r_.uniform(-.08, .08), s * .25, (0 if s < 0 else 180) + r_.uniform(-9, 9)), k + 30 * j)
    for u in (-1.9, 1.1):                        # water, salt, and a lamp that stays with the table
        revolve(b, [(0, .002), (.050, .002), (.055, .010), (.058, .12), (.040, .18), (.034, .21), (.040, .235), (.036, .236), (.030, .21), (.036, .18), (.052, .12), (.050, .012), (0, .010)], kit.TINT, on(u, .03), 24, closed=False)
        for v in (-.05, .03):
            revolve(b, [(0, .001), (.018, .001), (.020, .004), (.016, .050), (.012, .058), (0, .060)], kit.BRONZE if v > 0 else FLAMES[3], on(u + .16, v), 16, closed=False)
SPOTS += canopy("Canopy_Long", 15.0, -3.6, 8.2, 4.9)
for k, (x, y, r_) in enumerate(((22.6, -4.5, .78), (25.4, -1.4, .70), (21.9, -.6, .62))):                 # round ones, for those who argue
    on = round_table(b, x, y, r_, f"Table_Round_{k + 1}")
    n = (6, 5, 4)[k]
    for i in range(n):
        a = 360 * i / n + 20 * k + rnd.uniform(-7, 7)
        away = rnd.choice((0, .05, .22))
        d = r_ + .20 + away
        sit(x + d * math.cos(math.radians(a)), y + d * math.sin(math.radians(a)), a + 180 + rnd.uniform(-10, 10) * (1 + 8 * away))
    for i in range(n - 2):
        a = math.radians(360 * i / n + 20 * k)
        if i % 2:
            tray(b, on((r_ - .20) * math.cos(a), (r_ - .20) * math.sin(a), math.degrees(a) + 90), 70 + 9 * k + i)
        else:
            a_cup(b, on((r_ - .25) * math.cos(a), (r_ - .25) * math.sin(a), rnd.uniform(0, 360)), 170 + 9 * k + i, COFFEE)
for k, (x, y) in enumerate(((12.3, 1.5), (15.5, 1.8), (18.7, 1.4))):
    on = table(b, x, y, 1.20, .86, f"Table_Four_{k + 1}", (4, -3, 0)[k], 2)
    for u, v, a in ((-.30, -.66, 90), (.30, -.68, 90), (-.30, .66, -90), (.30, .70, -90)):
        sit(x + u, y + v + rnd.uniform(-.02, .05) * (1 if v > 0 else -1), a + rnd.uniform(-12, 12))
    if k != 1:
        tray(b, on(-.28, -.22, 3), 90 + k)
        a_cup(b, on(.32, .18, 80), 95 + k, COFFEE)
    else:                                        # a table that somebody works at: the watch list, a cup gone cold, a pair of glasses
        for q, t in ((-.1, 4), (.16, -9)):
            rounded(b, on(q, -.12, t) @ T3(0, 0, .002), (.21, .297, .003), kit.PEARL, .0006, 1)
        a_cup(b, on(.42, .05, 130), 99, COFFEE)
        for s in (1, -1):
            revolve(b, [(.021, .001), (.024, .002), (.024, .004), (.021, .005), (.0195, .003)], kit.DARK, on(-.38 + s * .029, .16), 20)
SPOTS += canopy("Canopy_Four", 15.5, 1.6, 8.6, 2.6)
for k, psi in enumerate((-10.4, -3.6, 3.6, 10.4)):           # by the glass, for two: one on the bench, one with a back to the room
    c = hull(1, psi, .47, .98)
    a = math.degrees(math.atan2(c.y, c.x))
    on = round_table(b, c.x, c.y, .36, f"Table_Window_{k + 1}")
    q = c - Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)) * .62
    sit(q.x, q.y, a + (0, 14, -24, 0)[k])
    q = hull(1, psi, .47, .26)
    kit.SEATS.append(((q.x, q.y, 0), -Vector((q.x, q.y, 0)).normalized(), None))
    if k in (0, 2):
        a_cup(b, on(.10, .08, 40), 120 + k, COFFEE)
        a_cup(b, on(-.12, -.06, 220), 130 + k, None)
    revolve(b, [(0, .002), (.040, .002), (.044, .008), (.040, .016), (.010, .024), (.008, .10), (.045, .112), (.052, .125), (.050, .20), (.044, .206), (0, .207)], [kit.BRONZE] * 6 + [kit.LIT] * 2 + [kit.BRONZE] * 2, on(0, .18) if k % 2 else on(.0, -.20), 24, closed=False)
finish(b, "TablesPort")

# the table for two at the edge of the garden. Somebody lays both places, every evening
TWO = (10.3, 3.1)
two = pivot("Table_Two", (*TWO, 0))
b = bmesh.new()
M0 = Matrix.Translation(-Vector((*TWO, 0)))
home.board_(b, T3(0, 0, .0125), .95, .72, .74, 1, None, .06, WOOD)
on = lambda u, v, t=0: T3(u, v, .7605) @ kit.RZ(t)     # noqa: E731
kit.cloth(b, [[Vector((x, y, .7560 + .0015 * math.sin(9 * x + 5 * y))) for y in np.linspace(-.20, .20, 9)] for x in np.linspace(-.44, .44, 15)], .002, LINEN)
plate_(b, on(-.28, 0))
knife(b, on(-.28, -.16, 90))
spoon(b, on(-.28, .165, 90), True)
a_cup(b, on(-.10, .22, 200), 211)
finish(b, "Table_Two_Mesh", two)
second = pivot("Table_Two_Second", (0, 0, 0), two)
second["states"] = ["there", "gone"]
b = bmesh.new()
plate_(b, on(.28, 0))
knife(b, on(.28, .16, 90))
spoon(b, on(.28, -.165, 90), True)
a_cup(b, on(.10, -.22, 20), 212)
finish(b, "Table_Two_Second_Mesh", second)
for s in (1, -1):
    kit.place(f"Table_Two_Chair_{1 if s < 0 else 2:02d}", kit.again("Chair", chair), T3(s * .66, 0, .0125) @ kit.RZ(-90 if s < 0 else 90) @ kit.RZ(180) @ kit.RZ(0), two)
    block(f"Collision_Table_Two_Chair_{1 if s < 0 else 2:02d}", T3(s * .66, 0, .30), (.48, .44, .60), two)
    kit.SEATS.append(((s * .66, 0, 0), Vector((-s, 0, 0)), two))
block("Collision_Table_Two", T3(0, 0, .38), (.95, .72, .76), two)
for name, shape in (("Vase_Two", "vase_tulip"), ("Plant_tulip_01", "tulip_a_fresh")):
    empty(name, (0, 0, .7605), (0, -1, 0), two)["plant"] = shape
SPOTS.append((Vector((TWO[0], TWO[1], 5.9)), Vector((*TWO, .75)), 190))

# the galley: a counter that one walks along, and behind it the kitchen
b = bmesh.new()
G0, G1 = 9.6, 20.6
F = S.at((G0 + G1) / 2, B)
L = G1 - G0
rounded(b, F @ T3(0, -1.58, .46), (L, .62, .90), kit.PALE, .012, 3)
rounded(b, F @ T3(0, -1.58, .05), (L - .06, .56, .10), kit.DARK, .004)
for k in range(11):
    kit.plate(b, flat_at(F @ facing((-L / 2 + .5 + k * (L - 1) / 10, -1.892, .50), -Y) @ T3(-.46, -.33)), .92, .66, (kit.BLUE, WOOD)[k % 2], .010, .03, pull=False)
kit.slab(b, F @ T3(0, -1.60, .935), L + .06, .76, .040, WOOD, .05, [[(x + u * .17, .04 + v * .17) for u, v in [(math.cos(t), math.sin(t)) for t in np.linspace(0, math.tau, 24, endpoint=False)]] for x in (-3.6, -3.1, -2.6)], step=.4)
for s in (.10, -.06):                            # two bars to slide a tray along
    sweep(b, [F @ Vector((-L / 2 + .1, -2.12 + s, .88)), F @ Vector((L / 2 - .1, -2.12 + s, .88))], .013, kit.BRONZE, 12)
for k in range(8):
    sweep(b, smooth([F @ Vector(p) for p in ((-L / 2 + .3 + k * (L - .6) / 7, -1.88, .80), (-L / 2 + .3 + k * (L - .6) / 7, -2.12, .84), (-L / 2 + .3 + k * (L - .6) / 7, -2.20, .865))], 3), .010, kit.BRONZE, 8)
for k, x in enumerate((-3.6, -3.1, -2.6)):       # three pots; a lid lies beside the one that is in use
    m = F @ T3(x, -1.56, .955)
    revolve(b, [(.185, .002), (.185, .016), (.172, .020), (.165, .010), (.160, -.10), (0, -.10)], kit.SHADE, m, 32, closed=False)
    if k != 1:
        revolve(b, [(.178, .020), (.170, .034), (.06, .058), (.020, .060), (.018, .078), (.030, .084), (.030, .094), (0, .098)], kit.SHADE, m, 32, closed=False)
    else:
        revolve(b, [(.160, -.030), (0, -.028)], SOUP, m, 32, closed=False)
        sweep(b, smooth([m @ Vector(p) for p in ((.02, .02, -.05), (.06, .06, .05), (.13, .13, .20), (.16, .16, .22))], 4), .0055, kit.BRONZE, 8)
rr = random.Random(5)
rounded(b, F @ T3(-1.5, -1.58, .969), (.60, .36, .028), WOOD, .008, 2)
for k in range(3):                               # bread
    m = F @ T3(-1.66 + .17 * k, -1.57, 1.018) @ kit.RZ(90 + rr.uniform(-8, 8))
    loft(b, [[m @ Vector((x, .060 * math.sin(math.pi * min(.98, max(.06, (x + .14) / .28))) ** .5 * math.cos(t), .038 * math.sin(math.pi * min(.98, max(.06, (x + .14) / .28))) ** .5 * math.sin(t))) for t in np.linspace(0, math.tau, 14, endpoint=False)] for x in np.linspace(-.14, .14, 11)], CRUST)
bowl(b, F @ T3(-.55, -1.58, .955), WOOD, None, .20)
for k in range(13):
    a, q = k * 2.4, .035 * math.sqrt(k)
    kit.ball(b, F @ T3(-.55 + q * math.cos(a), -1.58 + q * math.sin(a), 1.02 - .10 * q + .030 * (k < 5)), (.036, .036, .033), FRUIT if k % 3 else FLAMES[2], 10)
for k in range(4):                               # bowls, plates, trays, clean and stacked
    for i in range((4, 3, 5, 2)[k]):
        bowl(b, F @ T3(.35 + .20 * k, -1.50, .955 + .014 * i), FLAMES[3], None) if k < 3 else None
for i in range(6):
    plate_(b, F @ T3(1.35, -1.55, .955 + .0075 * i), .125, kit.PEARL)
for i in range(8):
    m = F @ T3(4.7, -1.60, .956 + .010 * i) @ kit.RZ(rr.uniform(-2, 2))
    rounded(b, m @ T3(0, 0, .004), (.42, .30, .006), kit.SHADE, .002, 1)
for s, x in ((1, 2.6), (-1, 3.1), (1, 3.6)):     # tea, coffee, water, each with a tap
    m = F @ T3(x, -1.50, .955)
    revolve(b, [(0, .05), (.11, .05), (.125, .06), (.125, .38), (.11, .41), (.05, .43), (.018, .435), (.018, .46), (0, .462)], [kit.SHADE, kit.BRONZE, kit.PEARL if x != 3.1 else kit.BLUE, kit.BRONZE, kit.SHADE, kit.SHADE, kit.DARK, kit.DARK], m, 32, closed=False)
    for t in range(3):
        sweep(b, [m @ Vector((.09 * math.cos(2.1 * t), .09 * math.sin(2.1 * t), .06)), m @ Vector((.11 * math.cos(2.1 * t), .11 * math.sin(2.1 * t), 0))], .010, kit.SHADE, 8)
    sweep(b, smooth([m @ Vector(p) for p in ((0, -.12, .12), (0, -.17, .12), (0, -.185, .09))], 4), .010, kit.BRONZE, 10)
    rounded(b, m @ T3(0, -.16, .145), (.012, .045, .012), kit.DARK, .003)
block("Collision_Counter", F @ T3(0, -1.62, .50), (L + .06, .82, 1.0))
W = facing((0, 0, 0), -Y)                        # the back wall: shelves of jars, pans on a rail, ovens, and the slate
rounded(b, F @ T3(0, -.32, .46), (L - .2, .60, .88), kit.SHADE, .010, 2)
kit.slab(b, F @ T3(0, -.33, .915), L - .16, .66, .030, kit.SHADE, .03, (), step=.6)
for k in range(9):
    home.front(b, F @ facing((-L / 2 + .75 + k * (L - 1.5) / 8, -.6235, .50), -Y), .98, .72, ("door", "blue", "door")[k % 3] if k not in (3, 4) else "bronze")
for x in (-1.9, -.7):                            # two ovens with a window
    m = F @ facing((x, -.03, 1.62), -Y)
    rounded(b, m @ T3(0, 0, .16), (1.0, .66, .34), kit.SHADE, .020, 3)
    kit.framed(b, flat_at(m @ T3(-.36, -.20, .331)), .72, .36, r=.04, rim=.020, high=.010, fill=kit.DARK, bend=1, mat=kit.BRONZE)
    sweep(b, [m @ Vector((-.36, .25, .345)), m @ Vector((-.36, .25, .385)), m @ Vector((.36, .25, .385)), m @ Vector((.36, .25, .345))], .010, kit.BRONZE, 10)
for z in (1.45, 1.90):
    rounded(b, F @ T3(2.6, -.14, z), (4.3, .26, .028), WOOD, .006, 2)
    u = .55
    while u < 4.65:
        r_, h_ = rr.uniform(.045, .075), rr.uniform(.11, .24)
        m = F @ T3(u + r_, -.14, z + .014)
        g = rr.choice([kit.TINT, FLAMES[3], FLAMES[6], FLAMES[0], kit.BLUE])
        revolve(b, [(0, .001), (r_ * .9, .001), (r_, .008), (r_, h_ * .78), (r_ * .72, h_ * .9), (r_ * .72, h_), (r_ * .80, h_), (r_ * .80, h_ + .022), (0, h_ + .026)], [g] * 5 + [WOOD] * 3, m, 12, closed=False)
        u += 2 * r_ + rr.choice((.012, .02, .15))
    sweep(b, [F @ Vector((.48, -.275, z + .07)), F @ Vector((4.72, -.275, z + .07))], .006, kit.BRONZE, 8)
sweep(b, [F @ Vector((-5.2, -.10, 1.95)), F @ Vector((-2.6, -.10, 1.95))], .010, kit.BRONZE, 10)
for k in range(6):                               # pans and ladles; where the big ladle hangs, nothing hangs
    m = F @ facing((-5.0 + .42 * k, -.10, 1.94), -Y)
    if k == 4:
        revolve(b, [(0, .008), (.006, .008), (.006, .030), (.010, .034), (0, .036)], kit.BRONZE, m, 10, closed=False)
        continue
    r_ = (.15, .13, .11, .05, 0, .045)[k]
    sweep(b, [m @ Vector((0, -.01, .02)), m @ Vector((0, -.24, .02))], .007, kit.SHADE, 8)
    revolve(b, [(0, .004), (r_ * .9, .004), (r_, .014), (r_, .050), (r_ * .97, .050), (r_ * .88, .012), (0, .010)], (kit.BRONZE, kit.SHADE)[k % 2], m @ T3(0, -.24 - r_), 28, closed=False)
rounded(b, F @ T3(0, -.20, 2.62), (L - .2, .40, .10), kit.SHADE, .016, 3)
rounded(b, F @ T3(0, -.34, 2.566), (L - .5, .10, .014), kit.LIT, .004, 2)
m = F @ facing((4.0, -1.55, 1.42), (-.25, -1, .12))           # the slate stands on the counter's end
rounded(b, m @ T3(0, 0, -.012), (.66, .84, .020), WOOD, .008, 2)
paper(b, m, .60, MENU, False, .0040)
for s in (1, -1):
    sweep(b, [m @ Vector((s * .22, .30, -.02)), F @ Vector((4.0 + s * .22, -1.32, .957))], .008, kit.BRONZE, 8)
finish(b, "Galley")
block("Collision_Galley", F @ T3(0, -.33, 1.2), (L - .1, .66, 2.4))

# ================================================================ the garden: whoever crosses the room walks through it
SOIL = .40
BEDS = {"Starboard": (-7.0, -2.0, -3.7, .1), "Port": (2.0, 7.2, -3.1, 1.3), "Aft": (-4.9, 5.9, 5.35, 7.96)}
b, soil = bmesh.new(), bmesh.new()
soil_uv = soil.loops.layers.uv.verify()
for name, (x0, x1, y0, y1) in BEDS.items():
    w, d = x1 - x0, y1 - y0
    M = T3((x0 + x1) / 2, (y0 + y1) / 2)
    ring_ = lambda g, z, r=.55 if name != "Aft" else .25: [M @ Vector((x, y, z)) for x, y in kit.ring_of(lambda u, v, l: (u, v), -w / 2, w / 2, -d / 2, d / 2, g, 0, r, 8, 12)]     # noqa: E731
    loft(b, [ring_(g, z) for g, z in ((-.05, .0), (-.05, .070), (0, .080), (0, .395), (.030, .400), (.040, .410), (.040, .440), (.030, .450), (-.330, .450), (-.340, .440), (-.340, .30))],
         lambda i, k: (kit.DARK, kit.DARK, STONE, WOOD, WOOD, WOOD, WOOD, WOOD, WOOD, kit.SHADE)[i], cap=False)
    for k in range(0, len(ring_(0, 0)), 3):       # joints of the stone
        p, q = ring_(.0005, .085)[k], ring_(.0005, .385)[k]
        c = M.translation
        box(b, (p.lerp(q, .5)), (.006, .006, .30), kit.DARK)
    G = np.array([[(x, y) for x in np.linspace(x0 + .32, x1 - .32, round(w * 5))] for y in np.linspace(y0 + .32, y1 - .32, round(d * 5))])
    hump = lambda x, y: SOIL + .035 * math.sin(x * 1.7 + 1) * math.cos(y * 2.1) + .012 * math.sin(x * 7 + y * 5) + .008 * math.sin(x * 17 - y * 13)     # noqa: E731
    vs = [[soil.verts.new((x, y, hump(x, y))) for x, y in row] for row in G]
    for i in range(len(vs) - 1):
        for k in range(len(vs[0]) - 1):
            f = soil.faces.new((vs[i][k], vs[i][k + 1], vs[i + 1][k + 1], vs[i + 1][k]))
            f.material_index, f.smooth = EARTH, True
            for l in f.loops:
                l[soil_uv].uv = l.vert.co.x, l.vert.co.y
    for k in range(round(w * d * 2.4)):          # moss in patches, and stones from places that somebody has been to
        rr = random.Random(k + len(name) * 99)
        x, y = rr.uniform(x0 + .5, x1 - .5), rr.uniform(y0 + .5, y1 - .5)
        if rr.random() < .55:
            for q in range(5):                   # a cushion is a handful of small domes
                s_ = rr.uniform(.06, .15)
                u, v = x + rr.uniform(-.14, .14), y + rr.uniform(-.12, .12)
                kit.ball(soil, T3(u, v, hump(u, v) - .02), (s_, s_ * rr.uniform(.7, 1), rr.uniform(.035, .065)), MOSS, 8)
        else:
            s_ = rr.uniform(.05, .17)
            kit.ball(soil, T3(x, y, hump(x, y) + s_ * .15) @ kit.RZ(rr.uniform(0, 180)) @ Matrix.Rotation(rr.uniform(-.4, .4), 4, "X"), (s_, s_ * rr.uniform(.6, .9), s_ * rr.uniform(.4, .7)), rr.choice((FLAMES[4], kit.UMBER, kit.DARK, FLAMES[4])), 9)
    with layers.on(soil):                        # chips of bark, a few layers of them in places
        for k in range(round(w * d * 12)):
            rr = random.Random(k * 3 + len(name))
            x, y, s_ = rr.uniform(x0 + .36, x1 - .36), rr.uniform(y0 + .36, y1 - .36), rr.uniform(.012, .034)
            m = T3(x, y, hump(x, y) + .0100) @ kit.RZ(rr.uniform(0, 180)) @ Matrix.Rotation(rr.uniform(-.22, .22), 4, "X")
            f = soil.faces.new([soil.verts.new(m @ Vector((u * s_, v * s_ * .5, 0))) for u, v in ((-1, -.8), (.8, -1), (1, .7), (-.9, 1))])
            f.material_index = BARK[rr.random() < .35]
    line = [Vector((x0 + .42 + (w - .84) * t, y0 + d * .5 + (d * .5 - .45) * math.sin(t * 9 + len(name)), 0)) for t in np.linspace(0, 1, 40)]
    sweep(b, [p + Z * (hump(p.x, p.y) + .010) for p in line], .0065, kit.DARK, 6)           # the line that waters it drop by drop
    for (a0, a1, c0, c1) in ((x0, x1, y0, y0 + .34), (x0, x1, y1 - .34, y1), (x0, x0 + .34, y0, y1), (x1 - .34, x1, y0, y1)):
        block(kit.count(f"Collision_Bed_{name}"), T3((a0 + a1) / 2, (c0 + c1) / 2, .225), (a1 - a0, c1 - c0, .45))
    block(f"Collision_Bed_{name}_Soil", T3((x0 + x1) / 2, (y0 + y1) / 2, .20), (w - .6, d - .6, .40))
    if name != "Aft":                            # people sit on its edge
        for x in np.arange(x0 + 1.0, x1 - .8, 1.15):
            kit.SEATS.append(((x, y0 - .02, 0), Vector((0, -1, 0)), None))
            kit.SEATS.append(((x, y1 + .02, 0), Vector((0, 1, 0)), None))
    else:
        for x in np.arange(x0 + 1.0, x1 - .8, 1.15):
            kit.SEATS.append(((x, y0 - .02, 0), Vector((0, -1, 0)), None))
finish(b, "Beds")
finish(soil, "Beds_Soil")


def plant(kind, shape, x, y, a=0, z=None, parent=None):
    """A place for a plant of plants/<kind>; tools/plant_in.py puts it there. a: which way its front looks, degrees from -Y."""
    e = empty(kit.count("Plant_" + kind), (x, y, hump(x, y) if z is None else z), (math.sin(math.radians(a)), -math.cos(math.radians(a)), 0), parent)
    if shape:
        e["plant"] = shape
    return e


plant("elm", "elm_c", -4.6, -1.9, 40)
plant("elm", "elm_b", 4.7, -.9, 200)
plant("birch", "birch_b", 1.4, 6.55, 0)
for k, (x, y, kind, form, a) in enumerate((
        (-6.2, -3.0, "aspidistra", "a", 0), (-5.5, -3.0, "aspidistra", "b", 30), (-3.1, -3.0, "lily", "a", 10), (-2.75, -2.1, "aspidistra", "b", 80), (-6.1, -.8, "lily", "b", 250), (-3.2, -.7, "lily", "b", 150), (-5.0, -.6, "aspidistra", "a", 190), (-6.2, -1.9, "lily", "a", 270),
        (-2.8, -1.3, "aspidistra", "a", 90), (2.8, -2.4, "lily", "a", 0), (3.6, -2.4, "aspidistra", "a", 20), (5.4, -2.4, "lily", "b", 0), (6.4, -2.2, "aspidistra", "a", 40), (6.4, -.9, "lily", "b", 90), (6.3, .5, "aspidistra", "b", 120), (5.0, .6, "lily", "b", 180),
        (3.4, .6, "aspidistra", "a", 170), (2.8, -.4, "aspidistra", "b", 270), (2.8, .6, "lily", "b", 210), (-4.1, 6.1, "aspidistra", "a", 0), (-3.1, 6.2, "lily", "a", 0), (-2.2, 6.0, "aspidistra", "b", 0), (-1.0, 6.3, "lily", "b", 0), (-.1, 5.95, "aspidistra", "a", 0),
        (2.6, 6.0, "lily", "b", 0), (3.5, 6.2, "aspidistra", "b", 0), (4.3, 6.0, "lily", "b", 0), (5.1, 6.2, "aspidistra", "a", 0))):
    plant(kind, f"{kind}_{form}_" + ("thirsty" if k == 5 else "fresh"), x, y, a)
for name, (x0, x1, y0, y1) in BEDS.items():      # periwinkle covers most of the soil and leaves some of it bare, and daisies stand where they seeded themselves
    rr = random.Random(len(name) * 5)
    for i, x in enumerate(np.arange(x0 + .55, x1 - .50, .42)):
        for k, y in enumerate(np.arange(y0 + .55 + .1 * (i % 2), y1 - .50, .42)):
            if math.sin(x * 2.3 + len(name)) + math.sin(y * 2.9 + x * 1.1) + rr.uniform(-.5, .5) < -.95:
                continue
            e = plant("periwinkle", "periwinkle_" + "aabbc"[rr.randrange(5)] + "_fresh", x + rr.uniform(-.06, .06), y + rr.uniform(-.06, .06), rr.uniform(0, 360))
            if min(x - x0, x1 - x, y - y0, y1 - y if name != "Aft" else 9) > .80:       # farther from whoever sits on the edge: the lighter version
                e["lod"] = 1
    for d in range(1 if name != "Aft" else 2):
        plant("daisy", "daisy_" + "ab"[d % 2] + "_fresh", rr.uniform(x0 + .6, x1 - .6), rr.choice((y0 + .56, y1 - .56)), rr.uniform(0, 360))
b = bmesh.new()                                  # wires up the aft wall, for what climbs
for k in range(10):
    x = -4.3 + 1.05 * k
    sweep(b, [Vector((x + .07, 7.80, .40)), Vector((x + .07, 7.80, 3.10))], .0016, kit.SHADE, 5)
    for z in (.9, 2.0, 3.0):
        sweep(b, [Vector((x + .07, 7.80, z)), Vector((x + .07, 7.96, z))], .005, kit.BRONZE, 6)
    if k not in (1, 3, 5, 7):
        plant("pothos", f"pothos_{'ab'[k % 2]}_fresh", x, 7.664)
for name, x, y, a in (("Water", -2.1, -3.2, 20),):           # a note stuck into the bed
    m = T3(x, y, .40) @ kit.RZ(a) @ facing((0, 0, .20), (0, -1, .25))
    sweep(b, [m @ Vector((0, -.26, -.004)), m @ Vector((0, .05, -.004))], .004, WOOD, 6)
    paper(b, m, .22, WATERED, False, .0050, back=True)
for x, y, a in ((-5.3, -2.5, 10), (4.0, -1.9, -14), (3.2, 5.95, 0), (-2.6, 5.9, 8)):          # labels: what it is, who brought it
    m = T3(x, y, .40) @ kit.RZ(a) @ facing((0, 0, .09), (0, -1, .5))
    rounded(b, m, (.11, .050, .004), FLAMES[3], .002, 1)
    sweep(b, [m @ Vector((0, -.02, -.003)), m @ Vector((0, -.14, -.003))], .003, kit.BRONZE, 6)
# the basin: water one hand deep over pebbles. Its cover stands beside it, for the hours without weight
c = Vector((-.1, 2.75, 0))
revolve(b, [(1.34, 0), (1.34, .17), (1.33, .185), (1.06, .185), (1.05, .175), (1.02, .060), (0, .055)], [STONE, STONE, STONE, STONE, STONE, kit.DARK], Matrix.Translation(c), 72, closed=False)
for k in range(150):
    rr = random.Random(k)
    a, q = rr.uniform(0, math.tau), .96 * math.sqrt(rr.random())
    s_ = rr.uniform(.022, .060)
    kit.ball(b, Matrix.Translation(c + Vector((q * math.cos(a), q * math.sin(a), .058))) @ kit.RZ(rr.uniform(0, 180)), (s_, s_ * .8, s_ * .45), rr.choice((FLAMES[4], kit.UMBER, kit.DARK, FLAMES[3], kit.GREY)), 8)
for q, a, s_ in ((.30, 1.2, .24), (.55, 4.4, .20), (.72, 2.9, .13)):
    kit.ball(b, Matrix.Translation(c + Vector((q * math.cos(a), q * math.sin(a), .10))) @ kit.RZ(a * 40), (s_, s_ * .75, .105), (FLAMES[4], kit.UMBER, FLAMES[4])[round(q * 10) % 3], 18)
sweep(b, smooth([c + Vector(p) for p in ((.98, .45, .10), (1.10, .52, .32), (.98, .46, .40), (.84, .40, .36))], 5), .016, kit.BRONZE, 14)
convex("Collision_Basin", [c + Vector((1.34 * math.cos(t), 1.34 * math.sin(t), z)) for t in np.linspace(0, math.tau, 16, endpoint=False) for z in (0, .185)])
finish(b, "GardenThings")
b = bmesh.new()
revolve(b, [(1.035, .135), (0, .135)], WATER, Matrix.Translation(c), 64, closed=False)
finish(b, "Basin_Water")

# the gardener's corner: a bench, pots, tools, and the patients
b = bmesh.new()
F = S.at(-6.85, B)
rounded(b, F @ T3(0, -.34, .865), (2.3, .66, .045), WOOD, .010, 2)
for x in (-1.05, 1.05):
    for y in (-.08, -.60):
        rounded(b, F @ T3(x, y, .425), (.060, .060, .84), kit.SHADE, .008, 2)
rounded(b, F @ T3(0, -.34, .26), (2.2, .58, .030), WOOD, .008, 2)
for s, (x, r_, h_) in enumerate(((-.85, .13, .24), (-.50, .11, .20), (.15, .15, .28), (.55, .09, .17), (.80, .09, .17))):         # pots under it
    for i in range(1 + (s > 2) * 2):
        revolve(b, [(0, .001), (r_ * .72, .001), (r_, h_), (r_ * 1.08, h_), (r_ * 1.08, h_ + .035), (r_ * .98, h_ + .035), (r_ * .9, h_ - .02), (r_ * .66, .02), (0, .02)], FLAMES[6], F @ T3(x, -.34, .275 + .05 * i), 24, closed=False)
for k, (x, shape) in enumerate(((-.85, "lily_small_thirsty"), (-.45, "aspidistra_small_dead"), (-.05, "lily_small_fresh"))):
    m = F @ T3(x, -.30, .8875)
    revolve(b, [(0, .001), (.070, .001), (.100, .130), (.108, .130), (.108, .155), (.098, .155), (.092, .140), (0, .138)], [FLAMES[6]] * 7 + [kit.SOIL], m, 28, closed=False)
    q = m @ Vector((0, 0, .138))
    plant(shape.split("_")[0], shape, q.x, q.y, 20 * k - 20, q.z)
m = F @ T3(.55, -.36, .8875)                     # a watering can, a trowel, string, gloves
revolve(b, [(0, .002), (.090, .002), (.095, .010), (.095, .17), (.080, .195), (.050, .20), (.046, .185), (0, .18)], kit.BLUE, m, 28, closed=False)
sweep(b, smooth([m @ Vector(p) for p in ((.08, 0, .04), (.17, 0, .12), (.25, 0, .21))], 4), .011, kit.BLUE, 10)
revolve(b, [(.011, -.02), (.034, .012), (.034, .018), (0, .020)], kit.BRONZE, Matrix.Translation(m @ Vector((.25, 0, .21))) @ facing((0, 0, 0), (.75, 0, .66)), 18, closed=False)
sweep(b, smooth([m @ Vector(p) for p in ((-.085, 0, .05), (-.16, 0, .12), (-.10, 0, .24), (0, 0, .245), (.04, 0, .195))], 4), .008, kit.BRONZE, 10)
m = F @ T3(.93, -.42, .8875) @ kit.RZ(30)
sweep(b, [m @ Vector((0, -.12, .014)), m @ Vector((0, 0, .014))], .013, WOOD, 10)
kit.ball(b, m @ T3(0, .08, .010), (.030, .070, .007), kit.SHADE, 12)
revolve(b, [(0, 0), (.032, 0), (.040, .020), (.040, .05), (.032, .07), (0, .07)], LINEN, F @ T3(.95, -.15, .8875), 20, closed=False)
q = F @ facing((-.35, 0, 1.55), -Y)              # who waters, on the wall, for everybody to see
paper(b, q, .40, ROTA, True, .0060)
for k in range(4):                               # tools on hooks
    m = F @ facing((.35 + .22 * k, 0, 1.75), -Y)
    sweep(b, smooth([m @ Vector(p) for p in ((0, .02, 0), (0, .02, .04), (0, -.005, .055), (0, .012, .070))], 4), .005, kit.BRONZE, 8)
    l = (.34, .46, .28, .40)[k]
    sweep(b, [m @ Vector((0, .0, .040)), m @ Vector((0, -l, .040))], .010, WOOD, 10)
    rounded(b, m @ T3(0, -l - .07, .040), ((.09, .15, .008), (.16, .05, .012), (.05, .16, .008), (.13, .10, .008))[k], kit.SHADE, .004, 2)
finish(b, "GardenersBench")
block("Collision_GardenersBench", F @ T3(0, -.34, .45), (2.3, .68, .90))
empty("Stand_Gardener", F @ Vector((0, -1.15, 0)), (0, 1, 0))

# ================================================================ a cup for everybody aboard
COLS, LINES, DX, DZ, LOW = 26, 6, .205, .245, 1.16
OWN = {(1, 2, 4): ("Captain", 901), (1, 3, 4): ("First_Officer", None), (1, 4, 4): ("Brandt", 933), (1, 5, 4): ("Lindqvist", 917), (1, 8, 3): ("Sarkis", 941), (1, 9, 2): ("Nare", 977), (1, 11, 3): ("Koskinen", 955), (1, 12, 3): ("Anton", 956), (1, 15, 3): ("Ruiz", 963), (-1, 6, 3): ("Joon", 971)}
TURNED = {(-1, 11, 4): ("Ines", 984), (-1, 12, 4): ("Tobias", 985), (1, 19, 2): ("Turned_03", 986)}
for s in (1, -1):
    b = bmesh.new()
    cups = [bmesh.new(), bmesh.new()]
    F = S.at(s * 6, -B)
    w = COLS * DX + .10
    rounded(b, F @ T3(0, -.012, LOW + LINES * DZ / 2 - .03), (w, .022, LINES * DZ + .10), WOOD, .006, 2)
    for x in (-1, 1):
        rounded(b, F @ T3(x * (w / 2 + .012), -.066, LOW + LINES * DZ / 2 - .03), (.028, .130, LINES * DZ + .14), WOOD, .008, 2)
    rounded(b, F @ T3(0, -.066, LOW + LINES * DZ + .030), (w + .05, .130, .028), WOOD, .008, 2)
    rounded(b, F @ T3(0, -.118, LOW + LINES * DZ + .012), (w - .04, .018, .010), kit.LIT, .002, 1)
    for j in range(LINES):
        z = LOW + j * DZ
        rounded(b, F @ T3(0, -.070, z - .011), (w, .118, .022), WOOD, .005, 2)
        sweep(b, [F @ Vector((-w / 2, -.132, z + .034)), F @ Vector((w / 2, -.132, z + .034))], .0032, kit.BRONZE, 6)        # a rail holds them when the weight goes
        for i in range(COLS):
            x = (i - (COLS - 1) / 2) * DX
            rounded(b, F @ T3(x, -.1305, z - .011), (.085, .003, .014), FLAMES[3] if (i * 7 + j * 3) % 9 else kit.BRONZE, .001, 1)     # a strip for a name
            rr = random.Random(i * 31 + j * 7 + s)
            m = F @ T3(x + rr.uniform(-.012, .012), -.072, z + .0005) @ kit.RZ(rr.choice((-70, -50, -35, 20, 200, 230, 250)) + rr.uniform(-15, 15))
            key = (s, i if s > 0 else i, j)
            if key in OWN or key in TURNED:
                name, seed = OWN.get(key) or TURNED[key]
                if seed is None:
                    empty("Cup_Place_" + name, m.translation, F.to_3x3() @ -Y)
                    continue
                o = pivot("Cup_" + name, m.translation, rot=m.to_euler())
                c = bmesh.new()
                h_ = a_cup(c, Matrix(), seed, None, True)
                finish(c, "Cup_" + name + "_Mesh", o)
                o["states"] = ["there", "gone", "turned"]
                o["turned"] = [round(math.pi, 4), 0.0, round(float(m.to_euler().z), 4)]
                o["turned_up_m"] = round(h_ + .0015, 4)
                if key in TURNED:
                    o.rotation_euler = (math.pi, 0, m.to_euler().z)
                    o.location.z += h_ + .0015
                continue
            if (i, j) in ((3, 0), (17, 5), (22, 1), (24, 0), (9, 0)) and s < 0 or (i, j) in ((21, 0), (7, 5)) and s > 0:
                continue                         # on watch, and the cup with them
            a_cup(cups[i >= COLS // 2], m, i * 100 + j * 13 + (7 if s > 0 else 0))
    finish(b, "CupRack_" + ("Port" if s > 0 else "Starboard"))
    for k, c in enumerate(cups):
        finish(c, f"Cups_{'Port' if s > 0 else 'Starboard'}_{k + 1}")
    block("Collision_CupRack_" + ("Port" if s > 0 else "Starboard"), F @ T3(0, -.07, LOW + LINES * DZ / 2), (w + .06, .14, LINES * DZ + .2))
    empty("Interact_Cups_" + ("Port" if s > 0 else "Starboard"), F @ Vector((0, -.95, 0)), F.to_3x3() @ Y)
b = bmesh.new()                                  # and where one fills and washes it: hot water, a basin, a cloth
for s in (1,):
    F = S.at(11.0, -B)
    home.unit(b, F, 3.0, .92, .52, [(-1.46, -.50, .10, .90, "door"), (-.50, .50, .10, .90, "wood"), (.50, 1.46, .10, .90, "door")], name="CupSink")
    revolve(b, [(.20, .946), (.19, .950), (.17, .944), (.14, .83), (.02, .80), (0, .80)], [kit.PEARL] * 3 + [kit.BRONZE] * 2, F @ T3(.7, -.27), 36, closed=False)
    sweep(b, smooth([F @ Vector(v) for v in ((.7, -.05, .94), (.7, -.05, 1.22), (.7, -.12, 1.28), (.7, -.22, 1.26), (.7, -.25, 1.19))], 5), .012, kit.BRONZE, 14)
    for k in range(5):
        a_cup(b, F @ T3(-.9 + .14 * k, -.25 + .03 * (k % 2), .944) @ kit.RZ(70 * k), 300 + k)
    kit.cloth(b, [[F @ Vector((.10 + .22 * u, -.515 - .008 * math.sin(6 * u) - .006 * (v > .1), .955 - .34 * v)) for v in np.linspace(0, 1, 7)] for u in np.linspace(0, 1, 9)], .003, LINEN)
finish(b, "CupSink_Things")

# ================================================================ to starboard: sound. A low stage in front of the glass
b = bmesh.new()
P0, P1, Q0, Q1 = -29.9, -24.9, -3.2, 5.2
rounded(b, T3((P0 + P1) / 2, (Q0 + Q1) / 2, .150), (P1 - P0, Q1 - Q0, .245), kit.DARK, .006)
kit.slab(b, T3((P0 + P1) / 2, (Q0 + Q1) / 2, .290), P1 - P0 + .06, Q1 - Q0 + .06, .034, WOOD, .30, (), step=1.0)
for k in range(25):                              # its boards run across, and the middle is worn by feet that keep time
    x0, y = P0 + (P1 - P0) * k / 25, Q0 - rnd.uniform(0, 2)
    while y < Q1 - .02:
        y0, y1 = max(y, Q0) + .002, min(y + 2.4, Q1) - .002
        if y1 - y0 > .08:
            r_ = BOARDS[rnd.randrange(8, 12) if rnd.random() < .5 * math.exp(-((x0 + 26.8) / 1.6) ** 2) else rnd.randrange(8)]
            z = .3095
            drawn(b, [(x0 + .198, y0, z), (x0 + .198, y1, z), (x0 + .002, y1, z), (x0 + .002, y0, z)], (r_[0], r_[1], r_[2] * (y1 - y0) / 2.4, r_[3]), FLOOR_)
        y += 2.4
for y in (-2.0, 4.0):
    rounded(b, T3(P1 + .19, y, .085), (.36, 1.5, .140), WOOD, .010, 3)
block("Collision_Stage", T3((P0 + P1) / 2, (Q0 + Q1) / 2, .153), (P1 - P0, Q1 - Q0, .308))
for y in (-2.0, 4.0):
    block(kit.count("Collision_Stage_Step"), T3(P1 + .19, y, .078), (.36, 1.5, .156))
ST = .307
M = T3(-28.3, 3.35, ST) @ kit.RZ(115)            # a piano that has come a long way: a corner is mended with another wood
rounded(b, M @ T3(0, 0, .62), (1.46, .34, 1.16), WOOD, .016, 3)
rounded(b, M @ T3(0, -.02, 1.215), (1.52, .42, .036), WOOD, .010, 3)
rounded(b, M @ T3(0, -.27, .675), (1.44, .30, .11), WOOD, .010, 2)
for s in (1, -1):
    rounded(b, M @ T3(s * .71, -.27, .72), (.050, .32, .16), WOOD, .014, 3)
    rounded(b, M @ T3(s * .68, -.36, .33), (.055, .075, .62), WOOD, .014, 2)
    rounded(b, M @ T3(s * .68, -.16, .030), (.085, .60, .060), WOOD, .014, 2)
for k in range(52):
    rounded(b, M @ T3(-.611 + .02395 * k, -.345, .742), (.0225, .150, .020), IVORY, .0025, 1)
    if k % 7 in (0, 2, 3, 5, 6) and k < 51:
        rounded(b, M @ T3(-.599 + .02395 * k, -.315, .757), (.0115, .092, .016), kit.DARK, .0025, 1)
rounded(b, M @ T3(0, -.235, .80), (1.28, .020, .13), WOOD, .006)
for s in (-1, 1):
    rounded(b, M @ T3(s * .06, -.30, .070), (.045, .12, .012), kit.BRONZE, .005, 2)
rounded(b, M @ T3(.70, -.02, 1.15), (.10, .36, .11), CRUST, .010, 2)
rounded(b, M @ T3(0, -.205, 1.02), (.66, .020, .020), kit.BRONZE, .005)
paper(b, M @ facing((-.11, -.196, 1.13), (0, -1, .14)), .19, SCORE, False, .004)
block("Collision_Piano", M @ T3(0, -.12, .62), (1.50, .66, 1.24))
for x, y in ((.45, .05), (.55, -.05)):
    a_cup(b, M @ T3(x, y - .03, 1.233), round(400 + 10 * x), None)
Ms = M @ T3(0, -.72)
rounded(b, Ms @ T3(0, 0, .46), (.72, .34, .060), home.LEATHER, .024, 3)
for s in (1, -1):
    for y in (1, -1):
        sweep(b, [Ms @ Vector((s * .30, y * .12, .43)), Ms @ Vector((s * .32, y * .135, .005))], .016, WOOD, 10)
block("Collision_Piano_Stool", Ms @ T3(0, 0, .24), (.72, .34, .49))
kit.SEATS.append((Ms.translation, M.to_3x3() @ Y, None))
M = T3(-28.6, -.3, ST) @ kit.RZ(68)              # a double bass on its stand
keys = [(0, .56), (.10, .56), (.20, .52), (.245, .43), (.215, .33), (.170, .24), (.165, .12), (.205, 0), (.290, -.12), (.325, -.26), (.290, -.40), (.18, -.50), (0, -.53)]
half_ = [Vector(q) for q in smooth([Vector((*q, 0)) for q in keys], 4)]
ring_ = half_ + [Vector((-p.x, p.y, 0)) for p in half_[::-1][1:-1]]
D = M @ T3(0, .10, .86) @ Matrix.Rotation(math.radians(78), 4, "X")
loft(b, [[D @ Vector((p.x * g, p.y * g, z)) for p in ring_] for g, z in ((.30, -.118), (.93, -.100), (.985, -.095), (1, -.088), (1, -.080), (.965, -.080), (.965, .080), (1, .080), (1, .088), (.985, .095), (.93, .100), (.30, .124))], lambda i, k: VARNISH)
sweep(b, [D @ Vector((0, .40, .125)), D @ Vector((0, 1.06, .085))], .021, VARNISH, 12)
loft(b, [[D @ Vector((x * w_, y, z + .0)) for x, z in ((-1, .140 - .03 * (y > .3)), (1, .140 - .03 * (y > .3)), (1, .150 - .03 * (y > .3)), (-1, .150 - .03 * (y > .3)))] for y, w_ in ((.02, .045), (.3, .036), (.95, .022))], kit.DARK)
kit.ball(b, D @ T3(0, 1.13, .085), (.030, .085, .045), VARNISH, 12)
rounded(b, D @ T3(0, -.10, .165), (.17, .018, .10), WOOD, .004)
for k in range(4):
    sweep(b, [D @ Vector(((k - 1.5) * .030, -.44, .118)), D @ Vector(((k - 1.5) * .030, -.10, .218)), D @ Vector(((k - 1.5) * .010, 1.05, .105))], .0013, kit.BRONZE, 4)
    sweep(b, [D @ Vector((-.07 if k % 2 else .07, 1.09 + .05 * (k // 2), .085)), D @ Vector((0, 1.09 + .05 * (k // 2), .085))], .005, kit.BRONZE, 6)
for s in (1, -1):
    sweep(b, smooth([D @ Vector(p) for p in ((s * .115, .03, .112), (s * .095, -.02, .114), (s * .110, -.08, .114), (s * .095, -.14, .113))], 4), .005, kit.DARK, 5)
sweep(b, [D @ Vector((0, -.53, 0)), D @ Vector((0, -.80, 0))], .007, kit.SHADE, 8)
for p in ((-.34, .36, .01), (.34, .36, .01), (0, -.16, .01)):
    sweep(b, [M @ Vector(p), M @ Vector((0, .22, .62))], .012, kit.SHADE, 8)
block("Collision_Bass", M @ T3(0, .10, .95), (.66, .60, 1.9))
for x, y, a in ((-26.6, 1.9, -62), (-26.4, .1, -96)):          # two stands, one with the page open
    M = T3(x, y, ST) @ kit.RZ(a + 180)
    for k in range(3):
        sweep(b, [M @ Vector((0, 0, .16)), M @ Vector((.24 * math.cos(2.1 * k), .24 * math.sin(2.1 * k), .008))], .007, kit.SHADE, 8)
    sweep(b, [M @ Vector((0, 0, .14)), M @ Vector((0, 0, 1.10))], .009, kit.SHADE, 10)
    q = M @ facing((0, 0, 1.18), (0, -1, .45))
    rounded(b, q, (.46, .32, .008), kit.SHADE, .004, 2)
    rounded(b, q @ T3(0, -.165, .018), (.46, .010, .040), kit.SHADE, .003, 1)
    if a == -62:
        paper(b, q @ T3(-.11, .01), .20, SCORE, False, .0070)
        paper(b, q @ T3(.11, .01), .20, SCORE, False, .0070, 180)
M = T3(-25.9, 4.55, ST) @ kit.RZ(-30)            # a drum, and somebody's case
revolve(b, [(0, .02), (.20, .02), (.21, .03), (.24, .25), (.21, .47), (.215, .475), (.205, .482), (0, .484)], [WOOD, WOOD, WOOD, WOOD, kit.BRONZE, kit.BRONZE, home.LINEN], M, 32, closed=False)
block("Collision_Drum", M @ T3(0, 0, .25), (.44, .44, .5))
finish(b, "Stage")
SPOTS += [(Vector((-24.0, y, 5.9)), Vector((-28.0, y * .8 + .6, 1.2)), 170) for y in (-3.3, 3.3)]
for k in range(3):                               # chairs, as the last evening left them
    for i in range(6 - k % 2):
        if (k, i) in ((0, 5), (2, 1)):
            continue
        x, y = -23.3 + 1.05 * k, -1.9 + 1.05 * i + .5 * (k % 2)
        a = math.degrees(math.atan2(1.0 - y, -27.5 - x))
        sit(x + rnd.uniform(-.06, .06), y + rnd.uniform(-.06, .06), a + rnd.uniform(-9, 9) + (70 if (k, i) == (1, 4) else 0))

# the school: a board with today's question, a low table, a rug with a ship on it
b = bmesh.new()
m = wall(-18, B, 1.95)
rounded(b, m @ T3(0, 0, .012), (3.72, 1.52, .024), WOOD, .008, 2)
paper(b, m, 3.56, CHALK, False, .0270)
rounded(b, m @ T3(0, -.79, .055), (3.5, .085, .020), WOOD, .006, 2)
for k in range(5):
    sweep(b, [m @ Vector((-.9 + .13 * k, -.772, .05)), m @ Vector((-.83 + .13 * k, -.772, .055 + .006 * k))], .006, FLAMES[(3, 0, 1, 2, 3)[k]], 8)
m = wall(-12, B, 2.05)                           # what the school thinks that the ship looks like
for k in range(8):
    w_ = .56
    paper(b, m @ T3(-1.95 + 1.30 * (k % 4) + .05 * (k // 4), .32 - .68 * (k // 4) + .04 * ((k * 5) % 3)), w_, CHILD[k], True, .0110, (2, -3, 1, 4, -2, 3, -4, 1)[k])
rounded(b, wall(-12, B, 2.05) @ T3(0, 0, .0035), (5.2, 1.62, .0080), WOOL, .003, 1)
on = None
home.board_(b, T3(-12.2, 5.5, .0125), 2.2, .90, .54, 2, "Table_School", .12, WOOD)
for k in range(9):
    rounded(b, T3(-13.0 + .2 * k, 5.35 + .22 * (k % 3), .5550) @ kit.RZ(31 * k), (.145, .0085, .0085), FLAMES[k % 7], .002, 1)
for k in range(4):
    q = T3(-12.9 + .48 * k, 5.45 + .1 * (k % 2), .5545) @ kit.RZ(12 * k - 20)
    rounded(b, q, (.30, .21, .0015), kit.PEARL, .0004, 1)
for k in range(6):
    sit(-13.0 + .8 * (k % 3), 5.5 + (.72 if k > 2 else -.72), -90 if k > 2 else 90, "Stool", lambda bm: stool(bm, .33))
kit.cloth(b, [[Vector((-17.9 + 1.5 * u, 5.35 + 1.05 * v, .0190)) for v in np.linspace(-1, 1, 7)] for u in np.linspace(-1, 1, 9)], .009, BROWN_ := home.BROWN)
q = T3(-17.6, 5.1, .024) @ kit.RZ(25)            # a wooden ship with six petals, one of them glued
kit.ball(b, q @ T3(0, 0, .13), (.085, .085, .085), FLAMES[0], 14)
for k in range(6):
    a = math.tau * k / 6
    p = q @ T3(-.05, 0, .13) @ Matrix.Rotation(a, 4, "X") @ T3(0, 0, .085) @ Matrix.Rotation(.5, 4, "Y")
    rounded(b, p, (.17, .072, .012), kit.BLUE if k else FLAMES[1], .005, 2)
sweep(b, [q @ Vector((.07, 0, .13)), q @ Vector((.42, 0, .13))], .018, WOOD, 10)
for s in (1, -1):
    sweep(b, [q @ Vector((.30, s * .075, .13)), q @ Vector((.46, s * .075, .13))], .028, FLAMES[1], 12)
    rounded(b, q @ T3(.36, s * .04, .13), (.02, .07, .012), WOOD, .003, 1)
for k in range(11):
    rr = random.Random(k)
    s_ = rr.choice((.05, .05, .07))
    rounded(b, T3(-18.6 + rr.uniform(0, .9), 5.0 + rr.uniform(0, .9), .0245 + s_ / 2) @ kit.RZ(rr.uniform(0, 90)), (s_, s_, s_), rr.choice((WOOD, CRUST, kit.BLUE, FLAMES[2], FLAMES[0])), .004, 2)
finish(b, "School")

def row_of_books(bm, m, width, seed, deep=.16, high=(.17, .235)):
    """Books on a shelf, some leaning: two boxes each, the cover and the pages. X along the shelf, Y up, Z out."""
    r, u = random.Random(seed), -width / 2
    hues = (kit.BLUE, kit.UMBER, kit.GREY, kit.PALE, home.LEATHER, kit.SHADE, *FLAMES[:3], FLAMES[4], FLAMES[5], LINEN)
    while u < width / 2 - .05:
        w, h, d = r.uniform(.016, .048), r.uniform(*high), deep * r.uniform(.72, 1)
        q = m @ T3(u + w / 2, h / 2 + .001, d / 2)
        if r.random() < .10:
            q = m @ T3(u + w / 2 + h * .10, h / 2 + .003, d / 2) @ Matrix.Rotation(-.20, 4, "Z")
            u += h * .20
        k = hues[r.randrange(len(hues))]
        box(bm, q, (w, h, d), k)
        box(bm, q @ T3(0, .0035, -.0035), (w - .005, h + .001, d), kit.PEARL)
        if w > .026:
            box(bm, q @ T3(0, .28 * h, d / 2 + .0012), (w - .005, .012, .0024), kit.BRONZE)
        u += w + .0015
    sweep(bm, smooth([m @ Vector(p) for p in ((-width / 2 - .012, .075, .004), (-width / 2 - .004, .075, deep + .010), (width / 2 + .004, .075, deep + .010), (width / 2 + .012, .075, .004))], 3), .0032, kit.DARK, 6)


# a table for a game that is older than any ship, and that the night watch plays against the day watch
b = bmesh.new()
M = T3(-17.2, .5, .0125) @ kit.RZ(4)
for s in (1, -1):
    rounded(b, M @ T3(s * .69, 0, .748), (1.36, 1.525, .026), kit.BLUE, .008, 2)
    box(b, M @ T3(s * .69, 0, .7624), (1.34, .016, .003), kit.PEARL)
    for v in (1, -1):
        box(b, M @ T3(s * .69, v * .748, .7624), (1.34, .018, .003), kit.PEARL)
        sweep(b, smooth([M @ Vector(p) for p in ((s * 1.05, v * .55, .735), (s * 1.10, v * .60, .40), (s * 1.16, v * .64, .012))], 4), .018, kit.SHADE, 10)
    box(b, M @ T3(s * 1.358, 0, .7624), (.018, 1.50, .003), kit.PEARL)
    sweep(b, [M @ Vector((s * 1.10, -.60, .40)), M @ Vector((s * 1.10, .60, .40))], .012, kit.SHADE, 8)
sweep(b, [M @ Vector((-1.10, 0, .40)), M @ Vector((1.10, 0, .40))], .012, kit.SHADE, 8)
for v in (1, -1):
    sweep(b, [M @ Vector((0, v * .80, .70)), M @ Vector((0, v * .80, .915))], .009, kit.BRONZE, 8)
box(b, M @ T3(0, 0, .838), (.0035, 1.59, .135), kit.DARK)
box(b, M @ T3(0, 0, .909), (.0060, 1.59, .014), kit.PEARL)
for x, y, a, c in ((.95, .38, 40, FLAMES[1]), (-1.02, -.30, 200, kit.DARK)):
    q = M @ T3(x, y, .768) @ kit.RZ(a)
    revolve(b, [(0, .0), (.078, .0), (.080, .003), (.078, .010), (0, .011)], c, q, 24, closed=False)
    rounded(b, q @ T3(-.115, 0, .007), (.095, .028, .022), WOOD, .007, 2)
kit.ball(b, M @ T3(.82, .30, .781), (.020, .020, .020), FLAMES[3], 12)
finish(b, "TableTennis")
block("Collision_TableTennis", M @ T3(0, 0, .42), (2.74, 1.55, .84))

# books and somewhere to read them, a game left standing in the middle of a move, and the board of notices
b = bmesh.new()
F = S.at(-12, -B) @ T3(0, -.045, 0)            # clear of the rail along the wall
for x in (-2.6, -.87, .87, 2.6):
    rounded(b, F @ T3(x, -.15, 1.50), (.036, .29, 2.96), WOOD, .006, 2)
for z in (.10, .48, .86, 1.24, 1.62, 2.00, 2.38, 2.76, 2.97):
    rounded(b, F @ T3(0, -.15, z), (5.2, .28, .026), WOOD, .005, 2)
rounded(b, F @ T3(0, -.012, 1.5), (5.2, .018, 2.9), kit.DARK, .003)
for c in range(3):
    for j, z in enumerate((.48, .86, 1.24, 1.62, 2.00, 2.38)):
        rr = random.Random(c * 9 + j)
        w_ = rr.uniform(.8, 1.55)
        side = rr.choice((-1, 1))
        row_of_books(b, F @ facing((-1.735 + 1.735 * c + side * (1.64 - w_) / 2, -.03, z + .0135), -Y), w_, c * 17 + j, .20, (.18, .30))
        if w_ < 1.25:
            m = F @ T3(-1.735 + 1.735 * c - side * .62, -.15, z + .013)
            g = rr.choice((FLAMES[0], FLAMES[5], FLAMES[2], FLAMES[6]))
            revolve(b, [(0, .001), (.05, .001), (.075, .06), (.060, .13), (.030, .17), (.038, .19), (.032, .19), (.024, .17), (0, .165)], g, m, 20, closed=False)
    for k in range(3):                           # baskets below, for what has no spine
        rounded(b, F @ T3(-1.735 + 1.735 * c + (k - 1) * .54, -.155, .27), (.48, .24, .28), (home.BROWN, LINEN, WOOL)[(k + c) % 3], .030, 3)
finish(b, "Books")
block("Collision_Books", F @ T3(0, -.16, 1.5), (5.3, .32, 3.0))
b = bmesh.new()
on = round_table(b, -18.0, -6.1, .42, "Table_Reading")
home.cup(b, on(.12, .1, 30), FLAMES[1], False)
for k, (w_, d_, h_, c) in enumerate(((.17, .24, .03, FLAMES[1]), (.15, .21, .022, kit.BLUE))):
    rounded(b, on(-.12, -.06, 14 * k) @ T3(0, 0, .0155 + .027 * k), (w_, d_, h_), c, .003)
on = table(b, -12.2, -4.6, .86, .86, "Table_Game", 8, 1)
for i in range(8):                               # a game of stones, in the middle of a move
    for j in range(8):
        box(b, on(-.28 + .08 * i, -.28 + .08 * j) @ T3(0, 0, .0035), (.078, .078, .006), (CRUST, kit.DARK)[(i + j) % 2])
rr = random.Random(2)
for k in range(23):
    i, j = rr.randrange(8), rr.randrange(8)
    if (i * 8 + j) % 23 != k:
        m = on(-.28 + .08 * ((k * 5) % 8), -.28 + .08 * ((k * 3 + k // 8) % 8)) @ T3(0, 0, .0066)
        h_ = (.022, .022, .022, .045, .060)[k % 5]
        revolve(b, [(0, .0), (.024, .0), (.026, .005), (.018, h_ * .5), (.022, h_ * .85), (.014, h_), (0, h_ + .002)], (FLAMES[3], FLAMES[5])[k % 2], m, 16, closed=False)
for k in range(5):
    revolve(b, [(0, .0), (.024, .0), (.026, .005), (.018, .011), (.022, .019), (.014, .022), (0, .024)], (FLAMES[3], FLAMES[5])[k % 2], on(.36, -.2 + .065 * k), 16, closed=False)
for a, far in ((8, .74), (188, 1.02)):
    sit(-12.2 + far * math.cos(math.radians(a)), -4.6 + far * math.sin(math.radians(a)), a + 180 + (25 if far > 1 else 0))
sit(-12.0, -3.55, 262)                           # and somebody who only watches
m = wall(13.9, -B, 2.05)
rounded(b, m @ T3(0, 0, .010), (1.7, 1.25, .020), WOOL, .004)
for s in (1, -1):
    rounded(b, m @ T3(0, s * .635, .014), (1.76, .030, .030), WOOD, .006, 2)
    rounded(b, m @ T3(s * .865, 0, .014), (.030, 1.30, .030), WOOD, .006, 2)
paper(b, m @ T3(-.42, .22), .56, CHOIR, True, .0235, -1)
paper(b, m @ T3(.38, .30), .52, LOST, True, .0235, 3)
paper(b, m @ T3(.34, -.30), .40, CHILD[7], True, .0235, -4)
paper(b, m @ T3(-.40, -.38), .30, WATERED, True, .0235, 2)
finish(b, "ReadingAndNotices")
b = bmesh.new()                                  # hangings from four looms, where the walls would be bare
for k, (x, s) in enumerate(((18, -1), (24, -1), (-24, -1), (24, 1))):
    F = S.at(x, s * B)
    w_, h_ = 1.55, 1.98
    for q, rect in ((-1.32, CLOTHS[k]), (1.32, CLOTHS[(k + 1) % 4])) if k == 1 else ((0, CLOTHS[k]),):
        W_ = w_ if k == 1 else 2.3
        h_ = 1.98
        sweep(b, [F @ Vector((q - W_ / 2 - .06, -.060, 3.02)), F @ Vector((q + W_ / 2 + .06, -.060, 3.02))], .014, WOOD, 12)
        cut = (rect[0], rect[1] + (0 if k == 1 else 60), rect[2], round(rect[2] * h_ / W_) if k != 1 else min(rect[3], round(rect[2] * h_ / W_)))
        n_, lay = 16, b.loops.layers.uv.verify()
        for back in (0, 1):
            g = [[b.verts.new(F @ Vector((q + W_ * (u / n_ - .5), -.050 - .010 * math.sin(u / n_ * 14 + k) * (v / 6) + .004 * back, 3.005 - h_ * v / 6))) for u in range(n_ + 1)] for v in range(7)]
            for v in range(6):
                for u in range(n_):
                    c = ((v + 1, u), (v + 1, u + 1), (v, u + 1), (v, u))
                    f = b.faces.new([g[i][j] for i, j in (c if not back else c[::-1])])
                    f.material_index, f.smooth = SHEETS, True
                    for l, (i, j) in zip(f.loops, c if not back else c[::-1]):
                        l[lay].uv = (cut[0] + 3 + (cut[2] - 6) * j / n_) / SHEET[0], 1 - (cut[1] + 3 + (cut[3] - 6) * i / 6) / SHEET[1]
finish(b, "Hangings", recalc=False)
b = bmesh.new()                                  # the instruments live in a cabinet of their own; the violin hangs where a child can't reach
F = S.at(-24, B)
home.unit(b, F, 4.4, .92, .56, [(-2.16, -1.08, .10, .90, "door"), (-1.08, 0, .10, .90, "wood"), (0, 1.08, .10, .90, "door"), (1.08, 2.16, .10, .90, "wood")], name="InstrumentCabinet")
home.violin(b, F @ facing((.9, 0, 2.15), -Y))
m = F @ T3(-1.1, -.28, .944)
rounded(b, m @ T3(0, 0, .06), (.78, .30, .12), home.LEATHER, .030, 4)
for k in range(4):                               # candles that have been lit more than once
    h_ = (.10, .055, .13, .03)[k]
    revolve(b, [(0, .0), (.035, .0), (.045, .006), (.022, .010), (.021, h_), (.016, h_ + .002), (.006, h_ - .004), (0, h_ - .004)], [kit.BRONZE] * 3 + [LINEN] * 4, F @ T3(.2 + .17 * k, -.30, .944), 18, closed=False)
finish(b, "Instruments")

def sofa(name, F, w, seats):
    """A sofa with an oak frame, seen from all sides. Its back is at +Y of F, and whoever sits in it looks along -Y."""
    b = bmesh.new()
    for s in (1, -1):
        for y in (-.36, .36):
            rounded(b, F @ T3(s * (w / 2 - .035), y, .31 if y < 0 else .38), (.07, .07, .62 if y < 0 else .76), WOOD, .012, 2)
        rounded(b, F @ T3(s * (w / 2 - .035), 0, .635), (.09, .86, .035), WOOD, .012, 2)
        rounded(b, F @ T3(s * (w / 2 - .035), 0, .24), (.045, .66, .09), WOOD, .008, 1)
    for y in (-.36, .36):
        rounded(b, F @ T3(0, y, .24), (w - .13, .045, .10), WOOD, .008, 1)
    rounded(b, F @ T3(0, 0, .275), (w - .12, .70, .020), kit.SHADE, .004, 1)
    for z in (.46, .60, .74):
        rounded(b, F @ T3(0, .375, z), (w - .13, .026, .085), WOOD, .008, 1)
    c = (w - .16) / seats
    for k in range(seats):
        x = (k - (seats - 1) / 2) * c
        kit.cushion(b, F @ T3(x, -.02, .288), c - .01, .72, .15, (home.BROWN, WOOL)[k == 1], .012, k, 10, 9, .3)
        kit.cushion(b, F @ T3(x, .335, .60) @ Matrix.Rotation(math.radians(78), 4, "X"), c - .02, .42, .13, (home.BROWN, WOOL)[k == 1], .012, k + 5, 10, 7, .3)
        p = F @ Vector((x, -.02, 0))
        kit.SEATS.append(((p.x, p.y, 0), F.to_3x3() @ -Y, None))
    finish(b, name)
    block("Collision_" + name, F @ T3(0, 0, .22), (w, .80, .44))
    block("Collision_" + name + "_Back", F @ T3(0, .37, .44), (w, .10, .88))


sofa("Sofa_Reading", S.at(-18, -B) @ T3(0, -.52, .0125), 3.1, 4)

# between the garden and the stage: two sofas that face each other, where a conversation can last
b = bmesh.new()
kit.cloth(b, [[Vector((-11.6 + 1.75 * u, .6 + 1.55 * v, .0195)) for v in np.linspace(-1, 1, 9)] for u in np.linspace(-1, 1, 11)], .010, WOOL)
T_ = T3(-11.6, .6, .030)
rounded(b, T_ @ T3(0, 0, .355), (1.25, .66, .045), WOOD, .016, 3)
for s in (1, -1):
    rounded(b, T_ @ T3(s * .46, 0, .167), (.055, .52, .33), WOOD, .012, 2)
on = lambda u, v, t=0: T_ @ T3(u, v, .3785) @ kit.RZ(t)     # noqa: E731
a_cup(b, on(-.32, .16, 60), 610, COFFEE)
a_cup(b, on(.36, -.14, 200), 611, COFFEE)
for k, (w_, d_, h_, c_) in enumerate(((.24, .31, .018, kit.BLUE), (.17, .24, .026, FLAMES[0]))):
    rounded(b, on(.10, .05, 12 + 20 * k) @ T3(0, 0, .010 + .024 * k), (w_, d_, h_), c_, .003)
finish(b, "Lounge")
block("Collision_Lounge_Table", T_ @ T3(0, 0, .19), (1.25, .66, .38))
for s, a in ((1, 0), (-1, 180)):
    sofa(f"Sofa_{1 if s > 0 else 2}", T3(-11.6, .6 + s * 1.30, .0300) @ kit.RZ(a), 2.3, 3)

# one place for somebody who wants to be alone among people: a high back in the corner, the glass beside it, and a lamp of its own
b = bmesh.new()
N0 = T3(-28.35, -5.75) @ kit.RZ(183)            # its sitter looks along -Y of this frame, past the whole window, with a back to nobody
pts = smooth([(-.52, -.34), (-.55, .05), (-.44, .36), (0, .47), (.44, .36), (.55, .05), (.52, -.34)], 5)
rows = []
for (x, y), q in zip(pts, [None] * len(pts)):
    n = Vector((x / .55, y / .47, 0)).normalized()
    top = 1.42 + .05 * math.cos(x * 2.4) - .66 * max(0, min(1, (.26 - y) / .34)) ** 1.5
    rows.append([N0 @ (Vector((x, y, 0)) + n * g + Z * z) for g, z in ((.0, .14), (-.055, .17), (-.060, .45), (-.060, top - .05), (-.035, top), (.010, top), (.030, top - .03), (.030, .17))])
loft(b, rows, lambda i, k: (WOOD, WOOL, WOOL, WOOL, WOOL, WOOD, WOOD, WOOD)[k])
rounded(b, N0 @ T3(0, -.02, .30), (.96, .74, .18), WOOD, .020, 3)
kit.cushion(b, N0 @ T3(0, -.03, .395), .94, .74, .130, home.BROWN, .010, 3, 18, 16, .2, WOOL)
for x in (-.42, .42):
    for y in (-.30, .30):
        sweep(b, [N0 @ Vector((x, y, .22)), N0 @ Vector((x * 1.05, y * 1.08, .013))], .020, WOOD, 10)
kit.SEATS.append(((N0 @ T3(0, -.05)).translation, -(N0.to_3x3() @ Y), None))
block("Collision_QuietSeat", N0 @ T3(0, .05, .70), (1.16, 1.0, 1.4))
m = N0 @ T3(.90, -.10)
revolve(b, [(0, .013), (.15, .013), (.16, .020), (.15, .030), (.018, .045), (.014, .52), (.17, .535), (.18, .545), (.18, .560), (0, .560)], [kit.DARK, kit.SHADE, kit.SHADE, kit.SHADE, kit.BRONZE, WOOD, WOOD, WOOD, WOOD], m, 32, closed=False)
home.cup(b, m @ T3(.05, -.04, .560) @ kit.RZ(30), FLAMES[5], False)
m = N0 @ T3(-.82, .34)
revolve(b, [(0, .013), (.13, .013), (.14, .020), (.13, .030), (.013, .042), (.011, 1.50)], kit.BRONZE, m, 24, closed=False)
LAMP = m @ T3(.20, -.14, 1.50)
sweep(b, smooth([m @ Vector(p) for p in ((0, 0, 1.49), (.03, -.02, 1.62), (.12, -.09, 1.68), (.20, -.14, 1.62))], 5), .009, kit.BRONZE, 10)
revolve(b, [(.030, .115), (.060, .100), (.115, .0), (.112, -.004), (.100, .006), (.050, .082), (0, .085)], [kit.BRONZE, kit.BLUE, kit.BLUE, kit.LIT, kit.LIT, kit.LIT], LAMP, 28, closed=False)
finish(b, "QuietCorner")
SPOTS.append((LAMP.translation - Z * .01, LAMP.translation - Z * 1.0 + Vector((-.1, .1, 0)), 34))

# ================================================================ service, lamps, markers
b = bmesh.new()
kit.stores(b, S.at(-1.75, -B), "Collision_Locker_1", None, False)
kit.stores(b, S.at(1.75, -B), "Collision_Locker_2", None, True)
ready = [(-8.0, 3.02, -B), (8.0, 3.02, -B), (-16.2, 3.05, B), (22.0, 3.05, B), (16.0, 3.05, -B), (-22.0, 3.05, -B), (-9.6, 3.05, B), (.2, 3.05, B)]
for x, z, y in ready:
    kit.battery(b, wall(x, y, 3.10))
kit.print_(b, wall(1.9, -B, 2.55), "DRILL", .50, .398, "SHADE")
for x, y in ((-25.6, -B), (25.9, B)):
    home.intercom(b, wall(x, y, 1.45))
finish(b, "Fittings")
b = bmesh.new()                                  # one strong lamp for each tree, above and beside it
GROW = ((-3.3, -1.2, -4.6, -1.9), (3.6, -.3, 4.7, -.9), (.5, 5.2, 1.4, 6.5))
for x, y, tx, ty in GROW:
    d = (Vector((tx, ty, 2.6)) - Vector((x, y, 5.62))).normalized()
    M = Matrix.Translation(Vector((x, y, 5.62))) @ facing((0, 0, 0), d)
    revolve(b, [(0, -.16), (.10, -.16), (.12, -.14), (.17, .02), (.18, .04), (.172, .045), (.160, .030), (.06, .010), (0, .008)], [kit.SHADE, kit.SHADE, kit.SHADE, kit.BRONZE, kit.BRONZE, kit.BRONZE, kit.LIT, kit.LIT], M, 36, closed=False)
    sweep(b, [M @ Vector((0, 0, -.15)), Vector((x, y, H - .02))], .022, kit.SHADE, 10)
    SPOTS.append((M @ Vector((0, 0, .05)), Vector((tx, ty, 1.0)), 520))
finish(b, "TreeLamps")
empty("Entry_01", (0, -7.1, 0), (0, 1, 0))
for k, (x, y, d) in enumerate(((15.5, 5.3, Y), (11.2, 5.3, Y), (19.2, 5.3, Y), (-18, 6.6, -Y), (-26.9, 3.0, X), (-27.6, .0, X), (-25.6, 1.2, X), (-.1, .8, Y), (27.9, 5.9, X), (-28.9, 6.3, -X), (.3, -4.9, Y)), 1):
    empty(f"Stand_{k:02d}", (x, y, .307 if x < -25 and -3 < y < 5 else 0), d)
empty("Ship_Origin", -SHIP_AT, (0, -1, 0))
kit.tidy(root)
solid_room.close(root, also=[(x, y, z) for x in (-29, -24, -19, -14, -9, 0, 9, 13, 20, 27, 29) for y in (-6.9, -4.2, 0, 3.9, 6.4) for z in (1.0, 1.8)], skip=("Window_Port_Frames", "Window_Starboard_Frames"))
kit.seats()
kit.ceiling(lamps, "Room_Walls", "Ceiling", S, 2.3)
kit.strips(lamps, "Room_Walls", "Ceiling", "Cabin light", 150, 11, shell=S, color=(1, .95, .88), alert="dim")
glow = lambda n, m="Cabin light": room_lamps.joined(room_lamps.glowing(n, m))     # noqa: E731
pools = [p for p in room_lamps.glowing("CeilingPools", "Cabin light") if p.area > .3]
lamps.add("Pool", pools, 2000, color=(1, .96, .90), alert="dim", toward=-Z, cone=150)
lamps.add("Galley", [p for p in room_lamps.glowing("Galley", "Cabin light") if p.area > .05], 120, color=home.WARM, toward=(0, -.5, -1), alert="dim")
for name in ("Port", "Starboard"):
    lamps.add("Cups", [p for p in room_lamps.glowing("CupRack_" + name, "Cabin light") if p.area > .01], 22, color=home.WARM, toward=(0, .5, -1), alert="dim")
for k, (p, to, w) in enumerate(SPOTS):
    d = (to - p).normalized()
    big = w > 100
    lamps.add("Tree" if w > 500 else "Spot" if big else "Table", room_lamps.Patch(*(np.array(v) for v in ([tuple(p)], [tuple(d)], [.02])), "TreeLamps/Cabin light"), w, color=(1, .97, .92) if w > 500 else home.WARM, shape="disc", toward=d, sizes=(.2, .2) if big else (.14, .14), cone=70 if w > 500 else 60 if big else 110)
ready = [p for p in room_lamps.glowing("Fittings", "Emergency light") if p.area > .004]
lamps.add("Emergency", ready, 42 * len(ready), toward=lambda p: (p.normal[0], p.normal[1], -.35), **home.battery)
for s in (1, -1):                                # outside, above the glass: they light the petal's inside, so that somebody at the window sees its ribs and not a black wall
    for a in (-7, 7):
        p = hull(s, a, 5.1, 0, 34.1)
        d = Vector((s * .62, a * .012, .78)).normalized()
        lamps.add("Petal", room_lamps.Patch(*(np.array(v) for v in ([tuple(p)], [tuple(d)], [.05])), "Window/outside"), float(os.environ.get("PETAL", 650)), color=(1, .93, .84), shape="disc", toward=d, sizes=(.3, .3), cone=150, alert="dim")
lamps.report()
kit.export(root, os.path.join(OUT, "common_resolve_commons.glb"))
