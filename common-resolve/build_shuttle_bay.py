"""The starboard cargo bay of the Common Resolve: home of the shuttlecraft Good Errand. A team dresses here, boards, leaves and comes back.

    python tools/run_blender.py --shape common-resolve/build_shuttle_bay.py      writes common_resolve_cargo_02.glb; then tools/finish.py, and tools/plant_in.py, which sets the crates in

One comes in above the craft, from the ship's street. A platform, and beside it the control place behind its window; stairs and a hoist lead down to the foot of the craft's ramp. Below the control place hang the suits,
below the platform lies the gear. Whoever comes home walks down the ramp toward the wall with the painted shuttles, one for each return. Service happens toward the bow: gantry, boom with power, air and water, bench.

Everything is laid out in u, y and z: u is the way from the ship's middle out to the mouth, y and z are the ship's own, z from the bay's floor. Here the bay lies to starboard, so the model's x is -u: fin(), emp(), blk() and clip_()
mirror what they get. What can be read, and the suits, stand in true x. Ship_Origin says where the ship's origin lies. The mouth, its field and its doors belong to the ship's model. Pad_01 is where the craft stands, its nose to the field.
Clips: those of every cargo bay (Crane_Travel, Crane_Cross, Crane_Lower, Hoist_Raise), and Gantry_Roll (the gantry to the craft's side), Boom_Swing (power, air and water to the hatch in its side), Suit_Locker_nn_Open.
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]

U0, U1, Y0, Y1, H = 1.7, 21.3, 17.0, 41.0, 8.4
BOW = [(U0, Y0), (15.4, Y0), (U1, 21.0)]
MOUTH = (22.4, 38.4, .50, 8.10)
PAD = (12.6, 30.4)
LEVEL = 3.3
FLOOR_PX = 168                                   # of the painted floor, for each meter
HOME, BOARD, GO, NOTE, FREE, NAME, LOOK, BACK = (0, 0, 2560, 560), (0, 560, 1100, 900), (1100, 560, 600, 900), (1700, 560, 460, 620), (1700, 1180, 460, 280), (0, 1460, 1800, 420), (1800, 1460, 760, 420), (2160, 560, 400, 620)
SHEET = (2560, 1880)


def draw(floor, papers):
    """The floor as work and weather boots have left it, and what hangs on the walls."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
    font = lambda n, h: ImageFont.truetype(n, h)     # noqa: E731
    bold, hand = "bahnschrift.ttf", "C:/Windows/Fonts/segoepr.ttf"
    k = FLOOR_PX
    W, D = round((U1 - U0) * k), round((Y1 - Y0) * k)
    at = lambda x, y: ((x - U0) * k, D - (y - Y0) * k)     # noqa: E731
    rng, rnd = np.random.default_rng(5), random.Random(5)
    lay = Image.new("RGBA", (W, D), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    white, gold, red, blue = (214, 218, 220, 235), (214, 152, 40, 235), (190, 54, 34, 235), (90, 160, 250, 245)
    line = lambda pts, c, w: d.line([at(*p) for p in pts], fill=c, width=round(w * k), joint="curve")     # noqa: E731
    x, y = PAD
    hull = [(18.9, -1.0), (17.2, -2.9), (8.6, -3.2), (7.4, -2.2), (7.4, 2.2), (8.6, 3.2), (17.2, 2.9), (18.9, 1.0), (18.9, -1.0)]
    hull = [(a, y + b * 1.16) for a, b in hull]
    line(hull, gold, .09)                        # nothing but the craft stands inside this line
    for (a, b), (c, e) in zip(hull, hull[1:]):
        L = math.hypot(c - a, e - b)
        for q in range(int(L / .6)):
            t = (q + .5) * .6 / L
            px, py = a + (c - a) * t, b + (e - b) * t
            nx, ny = -(e - b) / L, (c - a) / L
            if nx * (px - x) + ny * (py - y) < 0:
                nx, ny = -nx, -ny
            s = .12
            d.polygon([at(px - s * ny, py + s * nx), at(px + s * ny, py - s * nx), at(px + s * ny + nx * .26 - .1 * ny, py - s * nx + ny * .26 + .1 * nx), at(px - s * ny + nx * .26 - .1 * ny, py + s * nx + ny * .26 + .1 * nx)], fill=gold)
    for s in (-1, 1):                            # where its four feet come down
        for q in (2.4, -1.7):
            a, b = x + q, y + 1.9 * s
            d.rectangle((*at(a - .42, b + .36), *at(a + .42, b - .36)), outline=white, width=round(.05 * k))
    line([(18.9, y), (U1, y)], white, .12)       # the way out
    for s in (-1, 1):
        line([(19.3, y + .62 * s), (20.0, y)], white, .12)
    for s in (-1, 1):                            # the way home: two blue lines from the ramp to the foot of stairs and hoist
        line([(7.2, y + 1.05 * s), (4.9, y + 1.05 * s)], blue, .07)
    line([(4.9, y - 1.05), (3.9, y - 1.05), (3.55, y - .7), (3.55, y + 1.4)], blue, .07)
    line([(4.9, y + 1.05), (4.9, y + 2.2)], blue, .07)
    for q in range(34):                          # behind this line a person hangs on a tether when the doors are open
        a, b = 21.4 + q * .58, 21.4 + q * .58 + .34
        if b < Y1:
            d.polygon([at(18.95, a), at(18.95, b), at(19.2, b + .20), at(19.2, a + .20)], fill=red)
    line([(18.95, 21.2), (18.95, 41)], red, .03)
    line([(19.2, 21.2), (19.2, 41)], red, .03)
    for a, b, c, e in ((8.9, 17.5, 14.6, 23.7),):     # where the gantry waits, and its track to the craft
        line([(a, b), (c, b), (c, e), (a, e), (a, b), (c, b)], white, .06)
        for u in (10.3, 12.7):
            line([(u, e), (u, 27.0)], white, .035)
    for a, b, c, e in ((15.2, 18.6, 17.4, 20.2),):
        line([(a, b), (c, b), (c, e), (a, e), (a, b), (c, b)], white, .06)
    a, b, c, e = 3.45, 32.9, 5.45, 35.5          # under the hoist
    for q in range(-20, 30):
        p0 = (a + q * .28, b)
        t0, t1 = max(0, (a - p0[0]) / (e - b)), min(1, (c - p0[0]) / (e - b))
        if t1 > t0:
            line([(p0[0] + t0 * (e - b), b + t0 * (e - b)), (p0[0] + t1 * (e - b), b + t1 * (e - b))], gold, .09)
    true = ImageOps.mirror(lay)                  # words are written as one reads them: the model turns this picture round
    d = ImageDraw.Draw(true)
    word = lambda s, u, v, h, c, a=0: None     # noqa: E731
    for s, u, v, h, c, a in (("GOOD ERRAND", 12.6, 26.05, .46, white, 180), ("GOOD ERRAND", 12.6, 34.75, .46, white, 0), ("RAMP", 6.35, 30.4, .55, white, 90)):
        f = font(bold, round(h * k))
        t = Image.new("RGBA", (round(6 * k), round(1 * k)), (0, 0, 0, 0))
        ImageDraw.Draw(t).text((t.width / 2, t.height / 2), s, font=f, fill=c, anchor="mm")
        t = t.rotate(a, expand=True)
        px, py = W - (u - U0) * k, D - (v - Y0) * k
        true.alpha_composite(t, (round(px - t.width / 2), round(py - t.height / 2)))
    lay = ImageOps.mirror(true)
    worn = np.asarray(lay).astype(np.float32)
    small = lambda n, s: np.asarray(Image.fromarray((rng.random((D // n + 1, W // n + 1)) * 255).astype(np.uint8)).resize((W, D), Image.BICUBIC)).astype(np.float32) / 255 * s     # noqa: E731
    wear = small(6, .5) + small(26, .35) + small(150, .55)
    alpha = worn[..., 3] / 255 * np.clip((1.06 - wear) * 3.4, .14, 1)
    base = np.array((88, 92, 96), np.float32)[None, None] * (.90 + .13 * small(300, 1) + .05 * small(40, 1) + .05 * small(2, 1))[..., None]
    for i in range(10):                          # each plate has come from another sheet
        for j in range(12):
            base[round(j * 2 * k):round((j + 1) * 2 * k), round(i * 2 * k):round((i + 1) * 2 * k)] *= rng.uniform(.93, 1.05)
    img = Image.fromarray(np.clip(base * (1 - alpha[..., None]) + worn[..., :3] * .80 * alpha[..., None], 0, 255).astype(np.uint8))
    marks, dark = Image.new("L", (W, D), 0), Image.new("L", (W, D), 0)
    m, m2 = ImageDraw.Draw(marks), ImageDraw.Draw(dark)
    for q in range(150):                         # bright scratches
        cx, cy, t, l = rnd.uniform(3, 20), rnd.uniform(18, 40.5), rnd.uniform(0, math.tau), rnd.uniform(.1, 1.0)
        m.line([at(cx, cy), at(cx + l * math.cos(t), cy + l * math.sin(t))], fill=rnd.randrange(30, 150), width=rnd.choice((1, 1, 2)))
    for s in (-1, 1):                            # the soles of its feet, never twice at quite the same place
        for q in (2.4, -1.7):
            for p in range(9):
                u, v = x + q + rnd.gauss(0, .10), y + 1.9 * s + rnd.gauss(0, .08)
                m2.rounded_rectangle((*at(u - .23, v + .20), *at(u + .23, v - .20)), round(.06 * k), fill=rnd.randrange(50, 110))
                m.rectangle((*at(u - .23, v + .20), *at(u + .23, v - .20)), outline=rnd.randrange(40, 120), width=1)
    for q in range(260):                         # dust of many worlds, from the ramp to the stairs
        u, v = rnd.uniform(3.4, 6.4), y + rnd.gauss(0, .55)
        t = rnd.choice((0, 180)) + rnd.uniform(-20, 20)
        foot = Image.new("L", (round(.34 * k), round(.14 * k)), 0)
        fd, c = ImageDraw.Draw(foot), rnd.randrange(14, 52)
        fd.rounded_rectangle((0, 3, round(.19 * k), round(.12 * k)), 9, fill=c)
        fd.rounded_rectangle((round(.22 * k), 4, round(.31 * k), round(.11 * k)), 7, fill=c)
        foot = foot.rotate(t, expand=True)
        px, py = at(u, v)
        marks.paste(255, (round(px), round(py)), foot) if q % 3 == 0 else dark.paste(140, (round(px), round(py)), foot)
    dark = dark.filter(ImageFilter.GaussianBlur(4))
    img = Image.composite(Image.new("RGB", (W, D), (186, 182, 172)), img, marks)
    img = Image.composite(Image.new("RGB", (W, D), (26, 26, 27)), img, dark)
    img.save(floor, quality=90)

    sheet = Image.new("RGB", SHEET, (226, 228, 226))
    d = ImageDraw.Draw(sheet)
    ink, grey, warn, good = (30, 38, 52), (118, 126, 138), (190, 54, 34), (36, 130, 84)
    a, b, w, h = HOME                            # one small shuttle for each time it came home, painted by whoever was there
    d.rectangle((a, b, a + w, b + h), fill=(226, 214, 190))
    for q in range(900):
        px, py = rnd.uniform(0, w), rnd.uniform(0, h)
        d.line([(px, py), (px + rnd.uniform(20, 90), py + rnd.uniform(-3, 3))], fill=(226 + rnd.randrange(-7, 7), 214 + rnd.randrange(-7, 7), 190 + rnd.randrange(-7, 7)), width=rnd.randrange(2, 7))
    d.text((60, 66), "Home again", font=font(hand, 92), fill=(24, 52, 104), anchor="lm")
    d.text((640, 78), "one for each time", font=font(hand, 46), fill=(24, 52, 104), anchor="lm")
    tones = ((24, 62, 128), (196, 74, 44), (222, 158, 46), (58, 126, 104), (120, 66, 112), (70, 78, 92), (206, 112, 120), (40, 128, 168))
    body = [(-1, .10), (-.78, -.16), (-.30, -.26), (.34, -.26), (.44, -.62), (.66, -.62), (.70, -.24), (1, -.12), (1, .22), (.62, .36), (-.70, .36)]
    cols, rows = 21, 4
    for q in range(cols * rows):
        r, c = divmod(q, cols)
        cx, cy = 90 + c * 119 + rnd.gauss(0, 7), 196 + r * 101 + rnd.gauss(0, 6)
        if q > 76:
            break
        if q == 48:                              # nobody painted here, and nobody has filled the gap
            continue
        s, t, col = rnd.uniform(37, 47), rnd.gauss(0, .07), tones[rnd.randrange(8)]
        child = q % 11 == 4
        pts = []
        for px, py in body:
            px, py = px * s + rnd.gauss(0, 5 if child else 1.6), py * s + rnd.gauss(0, 5 if child else 1.6)
            pts.append((cx + px * math.cos(t) - py * math.sin(t), cy + px * math.sin(t) + py * math.cos(t)))
        if q == 76:                              # the last one is drawn, and waits for its paint
            d.line(pts + pts[:1], fill=ink, width=3, joint="curve")
            continue
        d.polygon(pts, fill=col)
        if q % 3 == 0:
            d.ellipse((cx - s * .72, cy - s * .10, cx - s * .46, cy + s * .10), fill=(236, 228, 208))
        if q % 5 == 1:
            d.line([pts[-1], pts[-2], pts[-3]], fill=tuple(int(v * .6) for v in col), width=6)
        if child:
            for v in range(3):
                d.line([(cx + s * 1.1, cy + 6 * v - 6), (cx + s * 1.5, cy + 9 * v - 9)], fill=(222, 120, 40), width=5)
    a, b, w, h = BOARD
    d.rectangle((a, b, a + w, b + h), fill=(238, 240, 240))
    d.rectangle((a, b, a + w, b + 130), fill=(24, 52, 104))
    d.text((a + 40, b + 66), "Who flies, and who is back", font=font(bold, 70), fill=(238, 240, 242), anchor="lm")
    for q, (n, t) in enumerate((("Koskinen", "flies"), ("Ruiz", "flies, if Koskinen sleeps"), ("Brandt", ""), ("Sarkis", "brings the big bag"), ("Lindqvist", ""), ("Aalto", "no more rocks, please"), ("a guest", ""), ("somebody we find", "always free"))):
        y_ = b + 146 + 93 * q
        d.rectangle((a + 24, y_, a + w - 24, y_ + 84), fill=(250, 250, 248) if q < 7 else (214, 232, 250))
        d.text((a + 64, y_ + 43), str(q + 1), font=font(bold, 58), fill=(24, 52, 104), anchor="mm")
        d.text((a + 116, y_ + 42), n, font=font(hand, 46), fill=ink, anchor="lm")
        d.text((a + 540, y_ + 46), t, font=font(hand, 32), fill=(40, 60, 120), anchor="lm")
        if q < 6:
            d.ellipse((a + w - 104, y_ + 12, a + w - 44, y_ + 72), fill=good)
            d.line([(a + w - 90, y_ + 42), (a + w - 78, y_ + 54), (a + w - 58, y_ + 28)], fill=(240, 246, 240), width=8)
    a, b, w, h = GO                              # four pictures: suit, line, tool, and somebody who knows where you are
    d.rectangle((a, b, a + w, b + h), fill=(232, 236, 238))
    d.rectangle((a, b, a + w, b + 110), fill=(24, 52, 104))
    d.text((a + w / 2, b + 56), "Before you go", font=font(bold, 64), fill=(240, 244, 248), anchor="mm")
    for q, t in enumerate(("Suit sealed?", "Line clipped?", "Tool on you?", "Who knows?")):
        cx, cy = a + 110, b + 215 + 190 * q
        d.rounded_rectangle((a + 24, cy - 84, a + w - 24, cy + 84), 18, fill=(246, 248, 248))
        if q == 0:
            d.ellipse((cx - 44, cy - 58, cx + 44, cy + 30), fill=(214, 152, 40))
            d.rounded_rectangle((cx - 28, cy - 34, cx + 28, cy + 8), 14, fill=ink)
            d.rounded_rectangle((cx - 56, cy + 34, cx + 56, cy + 60), 10, fill=ink)
        elif q == 1:
            d.ellipse((cx - 50, cy - 46, cx - 6, cy + 46), outline=ink, width=14)
            d.line([(cx - 6, cy), (cx + 24, cy - 30), (cx + 58, cy + 26)], fill=(206, 110, 30), width=13, joint="curve")
        elif q == 2:
            d.line([(cx - 40, cy + 44), (cx + 20, cy - 20)], fill=ink, width=22)
            d.arc((cx + 2, cy - 58, cx + 58, cy - 2), 300, 200, fill=ink, width=16)
        else:
            d.ellipse((cx - 54, cy - 44, cx - 10, cy), fill=ink)
            d.pieslice((cx - 72, cy + 2, cx + 8, cy + 96), 180, 360, fill=ink)
            for v in range(3):
                d.arc((cx - 20 - 18 * v, cy - 40 - 18 * v, cx + 20 + 18 * v, cy + 0 + 18 * v), -40, 40, fill=good, width=8)
        d.text((a + 210, cy), t, font=font(bold, 50), fill=ink, anchor="lm")
    a, b, w, h = NOTE
    d.rectangle((a, b, a + w, b + h), fill=(250, 236, 150))
    d.multiline_text((a + 30, b + 40), "Left front foot\nsticks in the\ncold. Kick it.\n\nGently!!  - R.", font=font(hand, 52), fill=(30, 34, 60), spacing=10)
    a, b, w, h = FREE
    d.rectangle((a, b, a + w, b + h), fill=(240, 240, 236))
    d.multiline_text((a + 26, b + 28), "Coffee is for\nwhoever is out\nthere. Not for you.", font=font(hand, 38), fill=(150, 40, 30), spacing=8)
    a, b, w, h = NAME                            # painted straight on the wall
    d.rectangle((a, b, a + w, b + h), fill=(172, 180, 188))
    d.text((a + w / 2, b + h / 2 + 10), "CARGO 2", font=font(bold, 400), fill=(24, 52, 104), anchor="mm")
    a, b, w, h = LOOK
    d.rectangle((a, b, a + w, b + h), fill=(214, 152, 40))
    d.multiline_text((a + w / 2, b + h / 2), "Hoist moves.\nLook up, look down.", font=font(bold, 78), fill=(24, 24, 26), anchor="mm", align="center", spacing=18)
    a, b, w, h = BACK                            # a child's drawing
    d.rectangle((a, b, a + w, b + h), fill=(246, 244, 236))
    d.ellipse((a + 250, b + 60, a + 340, b + 150), fill=(236, 190, 60))
    d.polygon([(a + 50, b + 330), (a + 90, b + 260), (a + 270, b + 250), (a + 340, b + 300), (a + 330, b + 350), (a + 70, b + 360)], fill=(70, 120, 190))
    for v in range(4):
        px = a + 90 + 62 * v
        d.ellipse((px - 16, b + 420, px + 16, b + 452), fill=(90, 60, 50))
        d.line([(px, b + 452), (px, b + 520)], fill=(190 - 40 * v, 70 + 30 * v, 60), width=12)
        d.line([(px - 30, b + 470 - 14 * (v % 2)), (px + 30, b + 456)], fill=(190 - 40 * v, 70 + 30 * v, 60), width=7)
        for s in (-1, 1):
            d.line([(px, b + 518), (px + 14 * s, b + 566)], fill=ink, width=7)
    sheet.save(papers, quality=92)


if __name__ == "__main__" and "bpy" not in sys.modules:
    try:
        import bpy  # noqa: F401
    except ImportError:
        draw(*sys.argv[1:3])
        sys.exit()

import json  # noqa: E402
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
import suit_locker  # noqa: E402
from interior_kit import T3, Matrix, Vector, X, Y, Z, facing, flat_at, loft, revolve, rounded, smooth, sweep  # noqa: E402

OUT = os.environ.get("HALLS_OUT", HERE)
MID = Vector((-11.5, 29, 0))                     # the middle of the room in the ship's x and y: it becomes the origin of the model
MIR = Matrix.Diagonal((-1, 1, 1, 1))
rnd = random.Random(9)
home.begin("CommonResolveCargo02")
root, lamps = home.root, home.lamps
pics = [os.path.join(tempfile.gettempdir(), f"common_resolve_shuttle_bay_{n}.jpg") for n in ("floor", "papers", "screens")]
subprocess.run(["python", os.path.abspath(__file__), *pics[:2]], check=True)
PANES = {"docking": (0, 0, .5, .24), "around": (.5, 0, .5, .24), "flight": (0, .25, .5, .24), "doors": (.5, .25, .5, .24), "air": (0, .5, .5, .24), "keys_operations": (.5, .5, .24, .2)}
subprocess.run(["python", "-c", "import sys, json; from PIL import Image; keys, folder, path = json.loads(sys.argv[1]); out = Image.new('RGB', (2048, 2048))\n"
                "for k, (x, y, w, h) in keys.items():\n"
                "    out.paste(Image.open(f'{folder}/{k}.png').convert('RGB').resize((int(w * 2048), int(h * 2048)), Image.LANCZOS), (int(x * 2048), int(y * 2048)))\n"
                "out.save(path, quality=92)", json.dumps([PANES, os.path.join(HERE, "..", "ui", "instruments"), pics[2]])], check=True)


def printed(name, file, rough, metal=0):
    k = kit.add(kit.material(name, (.5, .5, .5), metal, rough))
    kit.picture(k, bpy.data.images.load(file), "Base Color")
    return k


def dressed(name, set_, color, rough, metal, deep=.6):
    m = kit.material(name, color, metal, rough)
    home.materials.dress(m, set_, color, rough, metal, deep)
    return kit.add(m)


DECK, SHEETS = printed("Display shuttle bay floor", pics[0], .52, .25), printed("Display shuttle bay papers", pics[1], .8)
DISPLAYS = kit.screen("bay", pics[2], 1.2)
STEEL = dressed("Bay steel", "brushed", (.155, .165, .175), .50, .55)
PLATE = dressed("Bay panels", "cast", (.385, .405, .425), .62, 0, .5)
WARMWALL = dressed("Warm panels", "cast", (.50, .445, .365), .66, 0, .5)
GUARD = dressed("Guard plates", "brushed", (.060, .080, .115), .45, .35)
GOLD = kit.add(kit.material("Crane yellow", (.44, .235, .030), 0, .42))
STRAP = [kit.add(kit.material("Strap " + n, c, 0, .85)) for n, c in (("red", (.24, .030, .018)), ("blue", (.030, .070, .20)), ("sand", (.30, .22, .11)))]
TIMBER = dressed("Packing wood", "brushed", (.23, .145, .075), .8, 0, .8)
OAK = dressed("Bench wood", "brushed", (.30, .175, .085), .5, 0, .6)
RUBBER = kit.add(kit.material("Rubber", (.014, .014, .015), 0, .85))
ORANGE = kit.add(kit.material("Rescue orange", (.56, .15, .020), 0, .5))
GUIDE = kit.add(kit.material("Guide light", (.10, .20, .40), 0, .3, 3))


# ---------------------------------------------------------------- what is laid out in u becomes the model's own x
def mm(m):
    return MIR @ m @ MIR


def turned_over(v):
    return Vector((-v[0], v[1], v[2]))


def fin(bm, name, parent=None, recalc=True, loc=(0, 0, 0)):
    for v in bm.verts:
        v.co.x = -v.co.x
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    return kit.finish(bm, name, parent, turned_over(loc), recalc=recalc)


def emp(name, loc, forward=(0, -1, 0), parent=None):
    return kit.empty(name, turned_over(loc), turned_over(forward), parent)


def piv(name, loc=(0, 0, 0), parent=None):
    return kit.pivot(name, turned_over(loc), parent)


def blk(name, m, size, parent=None):
    return kit.block(name, mm(m), size, parent)


def clip_(name, ob, keys):
    kit.clip(name, ob, "location", [(f, tuple(turned_over(v))) for f, v in keys])


def box(bm, m, size, mat):
    m = m if isinstance(m, Matrix) else Matrix.Translation(m)
    v = [bm.verts.new(m @ Vector((x * size[0] / 2, y * size[1] / 2, z * size[2] / 2))) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    for c in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([v[i] for i in c]).material_index = mat


def paper(bm, m, w, rect, lift=.004, turn=0):
    """A drawing on a wall, in true x: it can be read."""
    h, q = w * rect[3] / rect[2], m @ kit.RZ(turn)
    lay = bm.loops.layers.uv.verify()
    f = bm.faces.new([bm.verts.new(q @ Vector((x * w / 2, y * h / 2, lift))) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    f.material_index = SHEETS
    for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[lay].uv = (rect[0] + 3 + (rect[2] - 6) * u) / SHEET[0], 1 - (rect[1] + rect[3] - 3 - (rect[3] - 6) * v) / SHEET[1]


def beam(bm, a, b, w, h, mat, flange=.022, up=Z):
    """A steel beam with two flanges and a web, as wide as w and as high as h."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    side = d.cross(up).normalized()
    M = Matrix((side, d, side.cross(d))).transposed().to_4x4()
    M.translation = (a + b) / 2
    L = (b - a).length
    for s in (1, -1):
        rounded(bm, M @ T3(0, 0, s * (h / 2 - flange / 2)), (w, L, flange), mat, .004, 1)
    box(bm, M, (flange * .8, L, h - 2 * flange), mat)


def along(p, q, up=0.0):
    d = (q - p).normalized()
    s = Z.cross(d).normalized()
    M = Matrix((d, s, d.cross(s))).transposed().to_4x4()
    M.translation = (p + q) / 2 + Z * up
    return M


def rail(b, path, gap=1.45, name="Rail", board=True, solid=True):
    """A rail at the height of a hand, one at the knee and a board at the foot."""
    path = [Vector(p) for p in path]
    for z, r in ((1.06, .024), (.56, .015)):
        sweep(b, [p + Z * z for p in path], r, kit.BRONZE if z > 1 else STEEL, 12)
    for p, q in zip(path, path[1:]):
        L = (q - p).length
        n = max(1, round(L / gap))
        for i in range(n + 1):
            c = p.lerp(q, i / n)
            sweep(b, [c, c + Z * 1.05], .021, STEEL, 10)
            rounded(b, Matrix.Translation(c + Z * .008), (.09, .09, .016), STEEL, .004, 1)
        if abs(p.z - q.z) < .01 and board:
            rounded(b, along(p, q, .065), (L, .010, .11), GOLD, .003, 1)
        if solid:
            blk(kit.count(f"Collision_{name}"), along(p, q, .55), (L, .06, 1.10))


# ================================================================ the floor, walls and roof
b = bmesh.new()
lay = b.loops.layers.uv.verify()
area = [*BOW, (U1, Y1), (U0, Y1)]
GAP = .003


def clipped(x0, y0, x1, y1):
    """A plate of the floor, cut along the wall that runs aslant at the bow."""
    p = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    f = lambda q: (q[0] - 15.4) * 4 - (q[1] - 17) * 5.9     # noqa: E731
    out = []
    for i in range(4):
        q, r = p[i], p[(i + 1) % 4]
        if f(q) <= 0:
            out.append(q)
        if (f(q) < 0) != (f(r) < 0) and abs(f(q)) > 1e-9 and abs(f(r)) > 1e-9:
            t = f(q) / (f(q) - f(r))
            out.append((q[0] + (r[0] - q[0]) * t, q[1] + (r[1] - q[1]) * t))
    return out


for i in range(10):
    for j in range(12):
        x0, y0 = U0 + 2 * i, Y0 + 2 * j
        q = clipped(x0 + GAP, y0 + GAP, min(x0 + 2, U1) - GAP, y0 + 2 - GAP)
        if len(q) < 3:
            continue
        top = [b.verts.new((x, y, 0)) for x, y in q]
        f = b.faces.new(top)
        f.material_index = DECK
        for l in f.loops:
            l[lay].uv = (l.vert.co.x - U0) / (U1 - U0), (l.vert.co.y - Y0) / (Y1 - Y0)
        low = [b.verts.new((x, y, -.012)) for x, y in q]
        for a in range(len(q)):
            b.faces.new((low[a], low[(a + 1) % len(q)], top[(a + 1) % len(q)], top[a])).material_index = kit.DARK
b.faces.new([b.verts.new((x, y, -.012)) for x, y in area]).material_index = kit.DARK
fin(b, "Room_Floor", recalc=False)
blk("Collision_Room_Floor", T3(11.5, 29, -.15), (19.9, 24.4, .30))

WALLS = [(*BOW[:2], ()), (*BOW[1:], ()), ((U1, 21.0), (U1, Y1), ((MOUTH[0] - 21.0, MOUTH[1] - 21.0, MOUTH[2], MOUTH[3]),)), ((U1, Y1), (U0, Y1), ()), ((U0, Y1), (U0, Y0), ((Y1 - 38.75, Y1 - 37.25, LEVEL - .02, LEVEL + 2.28),))]
LEVELS = (0, 1.25, 3.20, 5.70, H)
b, back = bmesh.new(), bmesh.new()
for n, (p, q, holes) in enumerate(WALLS):
    p, q = Vector((*p, 0)), Vector((*q, 0))
    L, d = (q - p).length, (q - p).normalized()
    M = Matrix((d, Z.cross(d), Z)).transposed().to_4x4()
    M.translation = p
    cuts = sorted({0, L, *(v for h in holes for v in h[:2])})
    seams = []
    for u0, u1 in zip(cuts, cuts[1:]):
        k = max(1, round((u1 - u0) / 2.35))
        seams += [u0 + (u1 - u0) * i / k for i in range(k)]
    seams.append(L)
    edges = [v for h in holes for v in h[2:]]
    up = sorted({*LEVELS, *edges})
    up = [z for i, z in enumerate(up) if i == 0 or z - up[i - 1] > .06 or z in edges]
    for u0, u1 in zip(seams, seams[1:]):
        for z0, z1 in zip(up, up[1:]):
            if any(h[0] - .01 < (u0 + u1) / 2 < h[1] + .01 and h[2] - .01 < (z0 + z1) / 2 < h[3] + .01 for h in holes):
                continue
            f = back.faces.new([back.verts.new(M @ Vector(v)) for v in ((u0, 0, z0), (u0, 0, z1), (u1, 0, z1), (u1, 0, z0))])
            f.material_index = kit.DARK
            if z1 - z0 > .12:
                warm = n == 4 and 1.2 < z0 < 5.6 and z1 < 5.8          # the wall that one comes home to is warmer than the others
                rounded(b, M @ T3((u0 + u1) / 2, .016, (z0 + z1) / 2), (u1 - u0 - .014, .032, z1 - z0 - .014), GUARD if z1 < 1.3 else WARMWALL if warm else PLATE, .007, 1)
                if z0 > 3 and (round(u0 * 10) + round(z0 * 10)) % 3 == 0 and z1 - z0 > 1.5 and not warm:
                    kit.vent(b, flat_at(M @ facing(((u0 + u1) / 2, .033, z0 + .35), Y) @ T3(-.45, -.16)), .90, .32, 7)
        if u0 > .01 and not any(h[0] - .01 < u0 < h[1] + .01 and h[2] < .6 for h in holes):
            rounded(b, M @ T3(u0, .020, .62), (.10, .060, 1.20), STEEL, .010, 2)
    spans = [(0, L, 0, H)] if not holes else [(0, holes[0][0], 0, H), (holes[0][1], L, 0, H), (holes[0][0], holes[0][1], 0, holes[0][2]), (holes[0][0], holes[0][1], holes[0][3], H)]
    for i, (u0, u1, z0, z1) in enumerate(spans):
        blk(f"Collision_Wall_{n + 1}{'abcd'[i]}", M @ T3((u0 + u1) / 2, -.10, (z0 + z1) / 2), (u1 - u0 + .3 * (not holes), .264, z1 - z0))
bmesh.ops.remove_doubles(back, verts=back.verts[:], dist=.0005)
back.faces.new([back.verts.new((x, y, H)) for x, y in area[::-1]]).material_index = kit.DARK
fin(back, "Room_Walls", recalc=False)
blk("Collision_Ceiling", T3(11.5, 29, H + .15), (19.9, 24.4, .30))
for i in range(5):                               # the roof in wide plates, between the frames
    for j in range(5):
        x0, x1 = U0 + .05 + 3.9 * i, U0 + 3.9 * (i + 1) - .03
        y0, y1 = ((17.05, 19.25), (19.75, 23.95), (24.45, 28.65), (29.15, 33.35), (33.85, 38.05))[j]
        if j == 0 and i > 2 or j == 1 and i == 4:
            continue
        rounded(b, T3((x0 + x1) / 2, (y0 + y1) / 2, H - .016), (x1 - x0, y1 - y0, .032), PLATE, .007, 1)
    rounded(b, T3(U0 + 1.96 + 3.9 * i, 39.75, H - .016), (3.82, 2.30, .032), PLATE, .007, 1)
fin(b, "WallPlates")
FRAMES = (19.5, 24.2, 28.9, 33.6, 38.3)
DX0, DX1, DY0 = 5.5, 10.4, 37.2                  # the control place, up on the platform's level
b = bmesh.new()
for y in FRAMES:                                 # the ship's own frames come through the room
    end = min(U1, 15.4 + (y - .25 - 17) * 5.9 / 4) - .04
    beam(b, (U0 + .04, y, H - .26), (end, y, H - .26), .34, .45, STEEL, .030)
    for x in np.arange(U0 + 1.6, end - .5, 1.95):
        box(b, T3(x, y, H - .26), (.016, .30, .39), STEEL)
    for x, s in ((U0 + .21, 1), (end - .17, -1)):
        if x > 20 and MOUTH[0] < y < MOUTH[1]:
            continue
        low = LEVEL + 2.45 if x < 3 and y == 38.3 else 5.75 if x < 3 and y == 33.6 else .02        # the door and the stairs stay free
        beam(b, (x, y, low), (x, y, H - .48), .30, .34, STEEL, .028, X)
        for z in (.35, 2.9, 6.0):
            if z > low:
                box(b, T3(x, y, z), (.28, .29, .014), STEEL)
        if low < 1:
            rounded(b, T3(x, y, .012), (.46, .44, .024), kit.SHADE, .006, 1)
            for a, c in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                kit.fastener(b, T3(x + a * .19, y + c * .18, .024), .016)
        blk(kit.count("Collision_Frame"), T3(x, y, (H + low) / 2), (.36, .34, H - low))
        loft(b, [[Vector((x + s * .17, y + w, H - .485)), Vector((x + s * .17, y + w, H - 1.25)), Vector((x + s * .95, y + w, H - .485))] for w in (-.012, .012)], STEEL)
fin(b, "Frames")
b = bmesh.new()
LIGHTS = [(x, y) for y in (21.85, 26.55, 31.25, 35.95) for x in (7.2, 12.0, 16.8)] + [(x, 39.7) for x in (7.2, 12.0, 16.8)] + [(x, 18.2) for x in (7.2, 12.0)]
for x, y in LIGHTS:
    rounded(b, T3(x, y, H - .115), (3.2, .52, .12), kit.SHADE, .018, 2)
    rounded(b, T3(x, y, H - .177), (3.04, .36, .010), kit.LIT, .003, 1)
fin(b, "BayLights")

# ================================================================ the mouth, as one sees it from here
b = bmesh.new()
y0, y1, z0, z1 = MOUTH
ring = lambda g, x: [Vector((x, y, z)) for y, z in ((y0 - g, z0 - min(g, .46)), (y1 + g, z0 - min(g, .46)), (y1 + g, z1 + min(g, .24)), (y0 - g, z1 + min(g, .24)))]     # noqa: E731
loft(b, [ring(.42, U1 - .034), ring(.42, U1 - .16), ring(.40, U1 - .18), ring(.02, U1 - .18), ring(0, U1 - .16), ring(0, U1 + .02)], lambda i, k: STEEL if i != 2 else GUARD, cap=False)
for y in (y0 - .21, y1 + .21):
    for k in range(22):
        z = z0 + .10 + k * .34
        if z + .3 < z1:
            loft(b, [[Vector((x, y + .15 * u, z + v)) for u, v in ((-1, 0), (1, .14), (1, .30), (-1, .16))] for x in (U1 - .172, U1 - .1835)], GOLD)
for k in range(8):                               # the hinge lines of the field's emitters
    y = y0 + 1 + 2 * k
    rounded(b, T3(U1 - .19, y, z0 - .20), (.055, .90, .17), kit.SHADE, .012, 2)
    rounded(b, T3(U1 - .222, y, z0 - .20), (.014, .78, .050), kit.FIELD, .004, 1)
fin(b, "MouthFrame")
for n, y in enumerate((21.72, 39.15)):           # the state: a bar that stands upright when the doors are shut, and lies broken when only the field holds
    for tag, name, col in (("Shut", "Bay good", (.10, .85, .38)), ("Field", "Bay warning", (1, .16, .06))):
        K = next((i for i, m in enumerate(kit.MATS) if m.name == name), None)
        if K is None:
            K = kit.add(kit.material(name, tuple(v * .2 for v in col), 0, .4, 0))
            sh = bpy.data.materials[name].node_tree.nodes["Principled BSDF"]
            sh.inputs["Emission Color"].default_value = (*col, 1)
            sh.inputs["Emission Strength"].default_value = 5
        e = bmesh.new()
        for z, h in (((3.05, 1.30),) if tag == "Shut" else ((2.55, .30), (3.05, .30), (3.55, .30))):
            rounded(e, T3(U1 - .096, y - .14 * (1 if tag == "Field" else -1), z), (.030, .11, h), K, .010, 2)
        fin(e, f"Mouth_{tag}_{n + 1:02d}")["shows"] = "doors shut" if tag == "Shut" else "doors open, the field holds the air"
    e = bmesh.new()
    rounded(e, T3(U1 - .060, y, 3.05), (.055, .56, 1.60), kit.DARK, .016, 2)
    fin(e, f"MouthState_Case_{n + 1:02d}")
b = bmesh.new()                                  # lights in the floor lead the craft in, and the people on
for s in (-1, 1):
    for k in range(7):
        M = T3(20.4 - 2.05 * k, PAD[1] + 4.55 * s)
        revolve(b, [(.105, .0), (.100, .010), (.078, .012), (.074, .007), (0, .007)], [STEEL, STEEL, STEEL, GUIDE], M, 24, closed=False)
fin(b, "Guide_Lights")

# ================================================================ the platform and the stairs: one comes in above the craft
GX, PY = 5.4, 35.6
b = bmesh.new()
box(b, T3((U0 + GX) / 2 + .03, (PY + Y1) / 2, LEVEL - .035), (GX - U0 - .10, Y1 - PY - .08, .010), kit.DARK)
for j in range(3):
    u0, u1 = PY + (Y1 - PY) * j / 3, PY + (Y1 - PY) * (j + 1) / 3
    rounded(b, T3((U0 + GX) / 2 + .03, (u0 + u1) / 2, LEVEL - .014), (GX - U0 - .08, u1 - u0 - .010, .028), STEEL, .005, 1)
for y in (PY + .07, 38.0, Y1 - .14):
    beam(b, (U0 + .05, y, LEVEL - .17), (GX - .02, y, LEVEL - .17), .13, .24, STEEL, .016)
for x in (U0 + .30, GX - .07):
    beam(b, (x, PY + .14, LEVEL - .17), (x, Y1 - .2, LEVEL - .17), .11, .22, STEEL, .014)
beam(b, (GX - .07, PY + .14, .022), (GX - .07, PY + .14, LEVEL - .29), .16, .16, STEEL, .016, X)
rounded(b, T3(GX - .07, PY + .14, .0165), (.34, .32, .027), STEEL, .008, 1)
blk("Collision_Platform_Post", T3(GX - .07, PY + .14, 1.5), (.18, .18, 3.0))
rounded(b, T3((3.2 + 3.4) / 2, PY - .006, LEVEL - .13), (.20, .024, .30), GOLD, .005, 1)
rounded(b, T3(GX + .02, (PY + DY0) / 2, LEVEL - .13), (.024, DY0 - PY - .1, .30), GOLD, .005, 1)
fin(b, "Gallery")
blk("Collision_Gallery", T3((U0 + GX) / 2, (PY + Y1) / 2, LEVEL - .14), (GX - U0, Y1 - PY, .28))
HOIST = (3.42, 33.3, 5.34, 35.54)
b = bmesh.new()
rail(b, [(GX - .06, PY + .02, LEVEL), (GX - .06, DY0 - .06, LEVEL)])
STEPS, RUN = 18, .285
RISE = LEVEL / STEPS
for k in range(1, STEPS):
    y, z = PY - RUN * (k - .5), LEVEL - RISE * k
    rounded(b, T3(2.50, y, z - .016), (1.36, .300, .032), STEEL, .006, 1)
    rounded(b, T3(2.50, y - .136, z - .0105), (1.34, .030, .0260), GOLD, .003, 1)
foot = PY - RUN * (STEPS - 1) - .05
for x in (1.795, 3.205):
    p, q = Vector((x, PY + .02, LEVEL - .16)), Vector((x, foot - .02, .16))
    rounded(b, along(p, q), ((q - p).length, .030, .30), STEEL, .006, 1)
rail(b, [(3.24, PY - .02, LEVEL - .06), (3.24, foot + .12, .12)], 1.1, "StairRail")
p, q = Vector((U0 + .12, PY + .3, LEVEL + .96)), Vector((U0 + .12, foot + .1, 1.06))       # a rail along the wall as well
sweep(b, smooth([p, p.lerp(q, .05), q.lerp(p, .05), q], 3), .022, kit.BRONZE, 12)
for t in (.06, .36, .66, .94):
    c = p.lerp(q, t)
    sweep(b, [c - Z * .02, c + Vector((-.05, 0, -.07)), c + Vector((-.085, 0, -.07))], .010, STEEL, 8)
kit.convex("Collision_Stairs", [turned_over((x, y, z)) for x in (1.72, 3.22) for y, z in ((PY + .01, LEVEL), (PY + .01, LEVEL - .3), (foot, 0), (foot, .03), (PY + .01, LEVEL - .01))])
fin(b, "GalleryRails")

# ================================================================ the control place: one person sees the craft, the mouth and the door from here
b = bmesh.new()
CZ = LEVEL + 2.46
rounded(b, T3((DX0 + DX1) / 2 - .04, (DY0 + Y1) / 2, LEVEL - .014), (DX1 - DX0 + .08, Y1 - DY0 - .07, .028), STEEL, .005, 1)
box(b, T3((DX0 + DX1) / 2, (DY0 + Y1) / 2, LEVEL - .035), (DX1 - DX0, Y1 - DY0 - .08, .010), kit.DARK)
for y in (DY0 + .07, 39.1, Y1 - .14):
    beam(b, (DX0 - .05, y, LEVEL - .17), (DX1 - .02, y, LEVEL - .17), .13, .24, STEEL, .016)
for x in (DX0 + .05, DX1 - .07):
    beam(b, (x, DY0 + .14, LEVEL - .17), (x, Y1 - .2, LEVEL - .17), .11, .22, STEEL, .014)
beam(b, (DX1 - .09, DY0 + .14, .022), (DX1 - .09, DY0 + .14, LEVEL - .29), .16, .16, STEEL, .016, X)
rounded(b, T3(DX1 - .09, DY0 + .14, .0165), (.34, .32, .027), STEEL, .008, 1)
blk("Collision_Control_Post", T3(DX1 - .09, DY0 + .14, 1.5), (.18, .18, 3.0))
blk("Collision_Control_Floor", T3((DX0 + DX1) / 2, (DY0 + Y1) / 2, LEVEL - .14), (DX1 - DX0, Y1 - DY0, .28))
rounded(b, T3((DX0 + DX1) / 2, (DY0 + Y1) / 2 - .17, CZ + .06), (DX1 - DX0 + .24, Y1 - DY0 + .28, .12), GUARD, .020, 2)
rounded(b, T3((DX0 + DX1) / 2, DY0 - .300, CZ + .06), (DX1 - DX0 + .10, .012, .05), GOLD, .004, 1)
SILL_, TOP_ = LEVEL + .86, CZ - .02
lean = .22                                       # the panes lean out at the top, so that the lamps don't mirror in them
rounded(b, T3((DX0 + DX1) / 2, DY0 + .035, LEVEL + .43), (DX1 - DX0, .07, .86), kit.PALE, .010, 2)
rounded(b, T3((DX0 + DX1) / 2, DY0 - .008, LEVEL + .43), (DX1 - DX0 - .30, .018, .58), kit.BLUE, .010, 2)
rounded(b, T3(DX1 - .035, (DY0 + Y1) / 2 + .03, LEVEL + .43), (.07, Y1 - DY0 - .10, .86), kit.PALE, .010, 2)
rounded(b, T3(DX0 + .035, (DY0 + 39.1) / 2 + .03, LEVEL + .43), (.07, 39.1 - DY0 - .06, .86), kit.PALE, .010, 2)
rounded(b, T3((DX0 + DX1) / 2, DY0 + .03, SILL_ + .02), (DX1 - DX0 + .04, .16, .04), kit.BRONZE, .010, 2)
for k in range(5):                               # mullions
    x = DX0 + .045 + (DX1 - DX0 - .09) * k / 4
    p, q = Vector((x, DY0 + .03, SILL_ + .03)), Vector((x, DY0 + .03 - lean, TOP_))
    d = (q - p).normalized()
    M = Matrix((X, d.cross(X), d)).transposed().to_4x4()
    M.translation = (p + q) / 2
    rounded(b, M, (.07, .09, (q - p).length + .03), kit.SHADE, .012, 2)
for y in (DY0 + .09, 39.1, Y1 - .07):
    rounded(b, T3(DX1 - .035, y, (SILL_ + TOP_) / 2), (.07, .07, TOP_ - SILL_ + .06), kit.SHADE, .012, 2)
for y in (DY0 + .09, 39.1):
    rounded(b, T3(DX0 + .035, y, (LEVEL + TOP_) / 2), (.07, .07, TOP_ - LEVEL), kit.SHADE, .012, 2)
rounded(b, T3(DX1 - .035, (DY0 + Y1) / 2, SILL_ + .02), (.11, Y1 - DY0 - .1, .04), kit.BRONZE, .010, 2)
rounded(b, T3(DX0 + .035, (DY0 + 39.1) / 2, SILL_ + .02), (.11, 39.1 - DY0 - .1, .04), kit.BRONZE, .010, 2)
fin(b, "Control_Place")
blk("Collision_Control_Front", T3((DX0 + DX1) / 2, DY0 + .02, LEVEL + 1.2), (DX1 - DX0, .12, 2.4))
blk("Collision_Control_Side", T3(DX1 - .035, (DY0 + Y1) / 2, LEVEL + 1.2), (.08, Y1 - DY0, 2.4))
blk("Collision_Control_Inner", T3(DX0 + .035, (DY0 + 39.1) / 2, LEVEL + 1.2), (.08, 39.1 - DY0, 2.4))
b = bmesh.new()
for k in range(4):
    a, c = DX0 + .085 + (DX1 - DX0 - .09) * k / 4, DX0 + .005 + (DX1 - DX0 - .09) * (k + 1) / 4
    loft(b, [[Vector((a, DY0 + .03 + o, SILL_ + .04)), Vector((c, DY0 + .03 + o, SILL_ + .04)), Vector((c, DY0 + .03 - lean + o, TOP_)), Vector((a, DY0 + .03 - lean + o, TOP_))] for o in (-.006, .006)], kit.GLASS)
for x, y0_, y1_ in ((DX1 - .035, DY0 + .125, 39.065), (DX1 - .035, 39.135, Y1 - .105), (DX0 + .035, DY0 + .125, 39.065)):
    box(b, T3(x, (y0_ + y1_) / 2, (SILL_ + .04 + TOP_) / 2), (.012, y1_ - y0_, TOP_ - SILL_ - .04), kit.GLASS)
fin(b, "Control_Glass")

b = bmesh.new()                                  # its desk, in true x: screens can be read
CU = (DX0 + DX1) / 2
M = T3(-CU, DY0 + .47, LEVEL) @ kit.RZ(180)      # local -Y faces the user, who looks toward the bow: local Y
rounded(b, M @ T3(0, 0, .80), (4.3, .68, .045), GUARD, .012, 2)
for s in (-1, 0, 1):
    rounded(b, M @ T3(s * 2.05, .04, .40), (.07, .54, .76), STEEL, .010, 2)
rounded(b, M @ T3(0, -.345, .80), (4.3, .030, .060), OAK, .012, 2)


def pane(bm, m, w, h, key):
    """A screen in a cast frame. m: its middle, Z toward the eyes, Y up."""
    rounded(bm, m @ T3(0, 0, -.018), (w + .05, h + .05, .034), kit.SHADE, .010, 2)
    x, y, a, c = PANES[key]
    uv = bm.loops.layers.uv.verify()
    f = bm.faces.new([bm.verts.new(m @ Vector((sx * w / 2, sy * h / 2, .004))) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    f.material_index = DISPLAYS
    for l, (s, t) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[uv].uv = (x + .002 + (a - .004) * s, 1 - (y + c) + .002 + (c - .004) * t)


for s, key, w in ((-1.45, "around", .66), (-.55, "docking", .86), (.45, "doors", .74), (1.40, "air", .66)):
    q = M @ T3(s, .17, .86) @ facing((0, 0, .15), (0, -.90, .55))
    pane(b, q, w, .30, key)
    rounded(b, M @ T3(s, .23, .86), (.10, .10, .10), kit.DARK, .01, 1)
q = M @ T3(-.10, -.16, .823)
pane(b, q @ T3(-.45, 0, .030) @ Matrix.Rotation(math.radians(6), 4, "X"), .26, .21, "keys_operations")
for k in range(3):                               # door, field, boom: a guard over the one that lets the air out
    g = q @ T3(.05 + .16 * k, 0)
    rounded(b, g @ T3(0, 0, .008), (.12, .17, .016), kit.DARK, .004, 1)
    if k == 0:
        kit.button(b, g @ T3(0, 0, .016), .030, kit.RED)
        rounded(b, g @ T3(0, .075, .060) @ Matrix.Rotation(math.radians(62), 4, "X"), (.095, .12, .006), kit.GLASS, .002, 1)
    else:
        sweep(b, [g @ Vector((0, 0, .012)), g @ Vector((0, -.015, .12))], .008, kit.SHADE, 10)
        kit.ball(b, g @ T3(0, -.015, .135), (.021, .021, .024), (kit.BRONZE, kit.PEARL)[k - 1], 14)
home.cup(b, M @ T3(.86, -.16, .823) @ kit.RZ(40), kit.PEARL, False)
home.cup(b, M @ T3(.99, -.11, .823) @ kit.RZ(190), kit.BLUE, True)
g = M @ T3(1.95, .10, .822)                      # a microphone on a bent neck
revolve(b, [(0, 0), (.055, 0), (.055, .012), (.015, .020), (0, .020)], kit.SHADE, g, 20, closed=False)
sweep(b, smooth([g @ Vector(p) for p in ((0, 0, .015), (0, .01, .16), (-.03, -.07, .25), (-.06, -.17, .25))], 5), .006, kit.DARK, 8)
kit.ball(b, g @ T3(-.065, -.19, .25), (.018, .026, .018), kit.DARK, 12)
g = M @ T3(-2.0, .10, .822)                      # the lamp
sweep(b, smooth([g @ Vector(p) for p in ((0, 0, 0), (0, 0, .36), (.05, -.03, .46), (.22, -.12, .46))], 5), .010, kit.BRONZE, 10)
revolve(b, [(.02, .06), (.045, .055), (.080, 0), (.077, 0), (.040, .045), (0, .048)], [kit.BLUE, kit.BLUE, kit.BLUE, kit.LIT, kit.LIT], Matrix.Translation(g @ Vector((.24, -.13, .395))), 24, closed=False)
DESK_LAMP = g @ Vector((.24, -.13, .385))
kit.finish(b, "Console_Bay")
kit.block("Collision_Console_Bay", M @ T3(0, 0, .42), (4.3, .70, .84))
STOOLS = []
for n, x in enumerate((-.5, 1.25)):
    S_ = M @ T3(x, -.78, 0)
    b = bmesh.new()
    revolve(b, [(0, 0), (.25, 0), (.25, .018), (.05, .045), (.032, .06), (.032, .44), (.10, .47), (0, .47)], [kit.SHADE] * 4 + [kit.BRONZE, kit.SHADE, kit.SHADE], Matrix(), 32, closed=False)
    kit.cushion(b, T3(0, 0, .47), .44, .42, .07, kit.CLOTH, .02, 4 + n, 14, 12, .3)
    rounded(b, T3(0, -.225, .74) @ Matrix.Rotation(math.radians(8), 4, "X"), (.40, .045, .26), kit.CLOTH, .018, 3)
    for s in (-1, 1):
        sweep(b, smooth([Vector((s * .10, -.10, .455)), Vector((s * .11, -.24, .47)), Vector((s * .11, -.262, .66))], 4), .012, kit.BRONZE, 10)
    ob = kit.finish(b, f"Chair_{n + 1:02d}", None, S_.translation, rot=(0, 0, math.pi + (.35 if n else -.12)))
    kit.block(f"Collision_Chair_{n + 1:02d}", S_ @ T3(0, 0, .4), (.46, .46, .8))
    STOOLS.append(S_.translation.copy())
emp("Interact_Bay_Doors", (CU, DY0 + .6, LEVEL + .95), -Y)

# ================================================================ what hangs on the walls, in true x
b = bmesh.new()
WALL = lambda u, y, a: T3(-u, y) @ kit.RZ(a)     # a wall frame: -Y into the room. Inner wall 270, aft 0, bow 180     # noqa: E731
F = lambda y, z: facing((-(U0 + .034), y, z), -X)     # noqa: E731
m = F(24.6, 2.26)                                # the wall that they come home to
rounded(b, m @ T3(0, 0, .016), (7.96, 1.80, .032), OAK, .012, 2)
paper(b, m, 7.80, HOME, .0345)
for k in range(3):                               # paint and brushes wait below it
    revolve(b, [(0, 0), (.045, 0), (.045, .085), (.040, .085), (.040, .06), (0, .06)], [kit.PEARL, kit.PEARL, kit.PEARL, kit.PEARL, STRAP[k]], T3(-(U0 + .12), 20.95 + .13 * k, 1.342), 20, closed=False)
rounded(b, T3(-(U0 + .11), 21.1, 1.33), (.16, .62, .024), OAK, .008, 2)
sweep(b, [Vector((-(U0 + .12), 21.21, 1.37)), Vector((-(U0 + .07), 21.25, 1.55))], .005, OAK, 8)
m = F(36.45, LEVEL + 1.55)                       # beside the door: who flies
rounded(b, m @ T3(0, 0, .012), (1.30, 1.08, .024), kit.SHADE, .010, 2)
paper(b, m, 1.24, BOARD, .0265)
paper(b, F(39.35, LEVEL + 1.55), .62, GO, .004)
paper(b, F(40.05, LEVEL + 1.40), .26, FREE, .0035, 5)
q = facing((-(DX1 - .9), Y1 - .034, LEVEL + 1.55), -Y)
paper(b, q, .30, NOTE, .0035, -4)
paper(b, q @ T3(-.5, .02), .30, BACK, .0035, 3)
paper(b, facing((-8.2, Y0 + .034, 5.95), Y), 5.1, NAME, .0030)      # the bay's name on the bow wall, seen from platform and craft
kit.finish(b, "Papers")
b = bmesh.new()
kit.stores(b, WALL(U0 + .034, 36.3, 270), "Collision_Stores_1", None, False)
kit.stores(b, WALL(12.0, Y1 - .034, 0), "Collision_Stores_2", None, True)
kit.stores(b, WALL(U0 + .034, 40.55, 270) @ T3(0, 0, LEVEL), "Collision_Stores_3", None, False)
ready = [(U0 + .034, y, 270, z) for y, z in ((18.6, 2.45), (28.4, 3.6), (37.2, 2.45), (36.4, LEVEL + 2.35), (38.0, LEVEL + 2.62))] + [(x, Y1 - .034, 0, z) for x, z in ((7.9, 2.62), (12.0, 2.9), (17.2, 2.9), (7.9, LEVEL + 2.25))]
ready += [(x, Y0 + .034, 180, 2.9) for x in (4.6, 9.0, 13.6)]
for x, y, a, z in ready:
    kit.battery(b, WALL(x, y, a) @ facing((0, 0, z), -Y), .60, .065)
home.intercom(b, WALL(U0 + .034, 37.05, 270) @ facing((0, 0, LEVEL + 1.05), -Y))
home.intercom(b, WALL(U0 + .034, 28.95, 270) @ facing((0, 0, 1.45), -Y))
kit.water(b, WALL(U0 + .034, 19.6, 270))
kit.finish(b, "Fittings")
for k, y in enumerate((22.2, 25.6)):             # whoever waits for them sits here
    kit.bench(WALL(U0 + .034, y, 270) @ T3(0, -.02, 0), 2.2)
kit.planter(WALL(U0 + .034, 23.9, 270) @ T3(0, -.02, 0), .9, None, 1)
kit.planter(WALL(U0 + .034, 27.3, 270) @ T3(0, -.02, 0), .9, None, 0)

# ================================================================ below the control place hang the suits. A team dresses side by side, with the craft in view
suit_locker.ORANGE = ORANGE
me = suit_locker.suit()
cases = kit.again("LockerCase", lambda b_: suit_locker.case(b_, 2.20))
for n in range(4):
    top = kit.pivot(f"Suit_Locker_{n + 1:02d}", (-(6.25 + 1.10 * n), Y1 - .036, 0))
    kit.place(f"Suit_Locker_{n + 1:02d}_Case", cases, Matrix(), top)
    if n != 2:                                   # one suit is out: it is being mended on the bench
        kit.place(f"Suit_Locker_{n + 1:02d}_Suit", me, T3(0, -.36, .152), top)
    for s in (1, -1):
        hinge = kit.pivot(f"Suit_Locker_{n + 1:02d}_Door_{'L' if s > 0 else 'R'}", (s * (suit_locker.WIDE / 2 - .004), -suit_locker.DEEP, .105), top)
        kit.place(f"Suit_Locker_{n + 1:02d}_Leaf_{'L' if s > 0 else 'R'}", kit.again(f"LockerDoor_{n}_{s}", lambda b_, s=s, n=n: suit_locker.door(b_, s, str(n + 1), 2.20)), Matrix(), hinge)
        kit.clip(f"Suit_Locker_{n + 1:02d}_Open", hinge, "rotation_euler", [(1, (0, 0, 0)), (40, (0, 0, s * math.radians(105)))])
    kit.block(f"Collision_Suit_Locker_{n + 1:02d}", T3(0, -suit_locker.DEEP / 2, 1.1), (suit_locker.WIDE, suit_locker.DEEP, 2.2), top)
    kit.empty(f"Interact_Suit_{n + 1:02d}", (0, -.95, 1.1), Y, top)
b = bmesh.new()
M = T3(7.9, 38.55)                               # the bench between them and the craft: boots go on here
rounded(b, M @ T3(0, 0, .43), (3.2, .42, .055), OAK, .016, 3)
for s in (-1, 0, 1):
    rounded(b, M @ T3(s * 1.35, 0, .205), (.07, .34, .41), STEEL, .010, 2)
rounded(b, M @ T3(0, 0, .14), (2.9, .30, .022), STEEL, .006, 1)
for k, (x, c) in enumerate(((-1.1, ORANGE), (-.35, kit.PEARL), (.6, kit.PEARL))):       # helmet bags below
    kit.cushion(b, M @ T3(x, 0, .152), .36, .28, .22, (STRAP[1], home.WOOL, STRAP[1])[k], .03, k, 12, 12, .5)
kit.cloth(b, [[M @ Vector((.95 + .36 * u, -.19 + .38 * v, .466 + .010 * math.sin(7 * u + 3 * v))) for v in np.linspace(0, 1, 8)] for u in np.linspace(0, 1, 8)], .010, home.LINEN)
fin(b, "Dressing_Bench")
blk("Collision_Dressing_Bench", M @ T3(0, 0, .23), (3.2, .44, .46))

# ================================================================ below the platform lies the gear
b = bmesh.new()
M = T3(U0 + .30, 39.0) @ kit.RZ(90)              # the shelves stand against the inner wall: local X runs along y
for s in (-1, 0, 1):
    for v in (-.24, .24):
        rounded(b, M @ T3(s * 1.55, v, 1.15), (.05, .05, 2.3), STEEL, .006, 1)
for z in (.16, .78, 1.38, 1.96):
    rounded(b, M @ T3(0, 0, z), (3.16, .55, .03), STEEL, .006, 1)
    rounded(b, M @ T3(0, -.285, z + .012), (3.16, .014, .07), GUARD, .004, 1)
for k, (x, z, w, h, c) in enumerate(((-1.2, .175, .60, .42, ORANGE), (-.45, .175, .60, .42, ORANGE), (.45, .175, .66, .50, kit.PALE), (1.18, .175, .60, .34, kit.BLUE), (-1.15, .795, .66, .34, kit.PALE), (-.42, .795, .52, .40, kit.PALE),
                                    (.42, .795, .56, .30, kit.BLUE), (1.12, .795, .66, .42, ORANGE), (-1.2, 1.395, .50, .30, kit.BLUE), (.38, 1.395, .52, .36, kit.PALE), (1.15, 1.395, .58, .28, kit.PALE))):
    q = M @ T3(x, .0, z)                         # cases with two latches and a handle on the side that one takes
    rounded(b, q @ T3(0, 0, h / 2), (w, .46, h), c, .022, 3)
    rounded(b, q @ T3(0, 0, h * .66), (w + .010, .470, .016), kit.SHADE, .004, 1)
    for s in (-1, 1):
        rounded(b, q @ T3(s * w * .32, -.236, h * .64), (.05, .018, .07), kit.BRONZE, .005, 1)
    sweep(b, smooth([q @ Vector(p) for p in ((-.08, -.228, h * .44), (-.075, -.262, h * .44), (.075, -.262, h * .44), (.08, -.228, h * .44))], 4), .009, kit.DARK, 8)
for k in range(3):                               # rolled stretchers and blankets on top, ropes in the gap
    revolve(b, [(0, -.27), (.11, -.27), (.115, -.25), (.115, .25), (.11, .27), (0, .27)], (STRAP[0], home.WOOL, STRAP[2])[k], M @ T3(-1.15 + .32 * k, 0, 2.092) @ Matrix.Rotation(math.radians(90), 4, "X"), 20, closed=False)
for k in range(5):
    sweep(b, [M @ Vector((-.42 + (.15 - .006 * k) * math.cos(t), -.10 + .04 * k, 1.575 + (.15 - .006 * k) * math.sin(t))) for t in np.linspace(0, math.tau, 25)], .014, STRAP[(0, 2, 0, 2, 0)[k]], 8)
for y in (38.0, 39.7):                           # light below the platform, and over the suits
    rounded(b, T3(3.6, y, LEVEL - .325), (2.4, .20, .050), kit.SHADE, .010, 2)
    rounded(b, T3(3.6, y, LEVEL - .3525), (2.26, .13, .008), kit.LIT, .002, 1)
fin(b, "Gear")
blk("Collision_Gear", M @ T3(0, 0, 1.15), (3.2, .60, 2.3))
b = bmesh.new()
for x in (6.7, 9.1):
    rounded(b, T3(x, 38.9, LEVEL - .325), (2.1, .20, .050), kit.SHADE, .010, 2)
    rounded(b, T3(x, 38.9, LEVEL - .3525), (1.96, .13, .008), kit.LIT, .002, 1)
fin(b, "SuitLights")
b = bmesh.new()
for y in (22.6, 26.6):                           # a soft light on the painted wall, hooded from the room
    rounded(b, T3(U0 + .36, y, 3.62), (.15, 3.6, .09), kit.SHADE, .020, 3)
    rounded(b, T3(U0 + .33, y, 3.572), (.085, 3.44, .008), kit.LIT, .002, 1)
    for s in (-1, 1):
        rounded(b, T3(U0 + .17, y + s * 1.3, 3.64), (.30, .04, .04), kit.SHADE, .006, 1)
fin(b, "HomeLights")
b = bmesh.new()
for y in (36.5, 39.6):
    rounded(b, T3(U0 + .30, y, LEVEL + 2.86), (.18, 1.5, .07), kit.SHADE, .012, 2)
    rounded(b, T3(U0 + .30, y, LEVEL + 2.820), (.12, 1.38, .010), kit.LIT, .003, 1)
    rounded(b, T3(U0 + .13, y, LEVEL + 2.87), (.20, .04, .04), kit.SHADE, .006, 1)
rounded(b, T3(CU, 39.4, CZ - .030), (2.2, .24, .05), kit.SHADE, .012, 2)
rounded(b, T3(CU, 39.4, CZ - .0585), (2.06, .16, .008), kit.LIT, .003, 1)
fin(b, "GalleryTopLights")

# ================================================================ the hoist, for a stretcher, a chair with wheels, and what is too heavy for the stairs
x0, y0, x1, y1 = HOIST
b = bmesh.new()
for y in (y0 + .09, y1 - .12):
    beam(b, (x1 + .12, y, .022), (x1 + .12, y, 4.9), .16, .18, GOLD, .016, X)
    rounded(b, T3(x1 + .12, y, .0165), (.34, .32, .027), STEEL, .008, 1)
beam(b, (x1 + .12, y0 + .02, 4.95), (x1 + .12, y1 - .02, 4.95), .16, .16, GOLD, .016)
fin(b, "Hoist_Masts")
b = bmesh.new()
q = facing((-(x1 + .215), (y0 + y1) / 2, 4.95), -X) @ T3(0, -.42)
rounded(b, q @ T3(0, 0, -.014), (1.12, .65, .030), kit.SHADE, .008, 1)
paper(b, q, 1.05, LOOK, .004)
kit.finish(b, "Hoist_Sign")
for k, y in enumerate((y0 + .09, y1 - .12)):
    blk(f"Collision_Hoist_Mast_{k + 1}", T3(x1 + .12, y, 2.5), (.20, .20, 5.0))
lift = piv("Hoist_Platform", ((x0 + x1) / 2, (y0 + y1) / 2, .09))
w, d = x1 - x0 - .06, y1 - y0 - .06
b = bmesh.new()
rounded(b, T3(0, 0, -.035), (w, d, .070), STEEL, .010, 1)
loft(b, [[Vector((-w / 2 + .02, -d / 2, z)), Vector((w / 2 - .02, -d / 2, z)), Vector((w / 2 - .02, -d / 2 - .95, z - .078)), Vector((-w / 2 + .02, -d / 2 - .95, z - .078))] for z in (-.004, -.010)], GOLD)         # a tongue, no steeper than 1 in 12
for s in (1, -1):
    rounded(b, T3(w / 2 + .07, s * (d / 2 - .09), .30), (.17, .12, .74), STEEL, .014, 2)
    sx = s * (w / 2 - .05)
    sweep(b, smooth([Vector((sx, -d / 2 + .1, 0)), Vector((sx, -d / 2 + .1, .98)), Vector((sx, -d / 2 + .2, 1.05)), Vector((sx, d / 2 - .2, 1.05)), Vector((sx, d / 2 - .1, .98)), Vector((sx, d / 2 - .1, 0))], 5), .020, kit.BRONZE, 12)
    sweep(b, [Vector((sx, -d / 2 + .1, .56)), Vector((sx, d / 2 - .1, .56))], .013, STEEL, 10)
    blk(f"Collision_Hoist_Side_{1 if s > 0 else 2}", T3(sx, 0, .53), (.05, d - .15, 1.06), lift)
m = T3(w / 2 - .14, .25, 0)
rounded(b, m @ T3(0, 0, .53), (.10, .14, 1.06), kit.SHADE, .014, 2)
kit.button(b, m @ facing((-.052, 0, .98), -X), .024, kit.FIELD)
kit.button(b, m @ facing((-.052, 0, .90), -X), .024, kit.PEARL)
fin(b, "Hoist_Platform_Mesh", lift)
blk("Collision_Hoist_Platform", T3(0, 0, -.04), (w, d, .08), lift)
emp("Interact_Hoist", (w / 2 - .55, .25, .95), X, lift)
c = Vector(((x0 + x1) / 2, (y0 + y1) / 2, .09))
clip_("Hoist_Raise", lift, [(1, c), (150, (c.x, c.y, LEVEL))])
gate = piv("Hoist_Gate", (x0 + .02, PY + .06, LEVEL))        # a chain across the platform's edge
b = bmesh.new()
L = GX - .08 - x0 - .02
for z in (.98, .52):
    for k in range(40):
        t = (k + .5) / 40
        M = T3(L * t, 0, z - .28 * t * (1 - t)) @ Matrix.Rotation(math.radians(90) + math.atan(.28 * (1 - 2 * t) / L), 4, "Y") @ Matrix.Rotation(math.radians(90) * (k % 2), 4, "Z")
        sweep(b, [M @ Vector((.011 * math.cos(a), 0, .034 * math.sin(a))) for a in np.linspace(0, math.tau, 9)], .0042, GOLD if k // 5 % 2 else STEEL, 5)
sweep(b, [Vector((0, 0, 0)), Vector((0, 0, 1.05))], .021, STEEL, 10)
fin(b, "Hoist_Gate_Mesh", gate)
blk("Collision_Hoist_Gate", T3(L / 2, 0, .55), (L, .06, 1.1), gate)

# ================================================================ the crane, over the craft's engines and coil only: in front of them the way in stays free to the roof
RZ_, RX = 7.60, (5.0, 11.4)
b = bmesh.new()
for x in RX:
    beam(b, (x, 17.35, RZ_), (x, Y1 - .25, RZ_), .18, .30, GOLD, .022)
    for y in FRAMES:
        rounded(b, T3(x, y, 7.835), (.22, .30, .164), STEEL, .008, 1)
    for y in (17.33, Y1 - .23):
        rounded(b, T3(x, y, RZ_ + .03), (.20, .06, .34), kit.DARK, .010, 1)
fin(b, "CraneRails")
bridge = piv("Crane_Bridge", (0, 20.6, 0))
b = bmesh.new()
for y in (-.30, .30):
    beam(b, (RX[0] - .32, y, RZ_ - .36), (RX[1] + .32, y, RZ_ - .36), .13, .28, GOLD, .018)
for x in RX:
    rounded(b, T3(x, 0, RZ_ - .190), (.16, 1.3, .060), STEEL, .012, 2)
    for y in (-.5, .5):
        for s in (1, -1):
            rounded(b, T3(x + s * .128, y, RZ_ - .155), (.050, .16, .20), STEEL, .012, 2)
rounded(b, T3(RX[0] + 1.1, .48, RZ_ - .36), (.9, .20, .22), kit.SHADE, .020, 2)
fin(b, "Crane_Bridge_Mesh", bridge)
trolley = piv("Crane_Trolley", (6.4, 0, RZ_ - .215), bridge)
b = bmesh.new()
rounded(b, T3(0, 0, .030), (.80, .84, .050), STEEL, .010, 2)
revolve(b, [(0, -.26), (.11, -.26), (.13, -.24), (.13, -.21), (.10, -.20), (.10, .20), (.13, .21), (.13, .24), (.11, .26), (0, .26)], kit.SHADE, T3(0, 0, .190) @ Matrix.Rotation(math.radians(90), 4, "X"), 28, closed=False)
for s in (1, -1):
    rounded(b, T3(0, s * .31, .14), (.26, .05, .20), GOLD, .012, 2)
fin(b, "Crane_Trolley_Mesh", trolley)
DROP = 1.3
cable = piv("Crane_Cable", (0, 0, .10), trolley)
b = bmesh.new()
for s in (1, -1):
    for v in (1, -1):
        sweep(b, [Vector((s * .05, v * .09, 0)), Vector((s * .05, v * .09, -1))], .006, kit.SHADE, 6)
fin(b, "Crane_Cable_Mesh", cable)
cable.scale = (1, 1, DROP)
hook = piv("Crane_Hook", (0, 0, .10 - DROP), trolley)
b = bmesh.new()
rounded(b, T3(0, 0, -.06), (.18, .30, .26), GOLD, .030, 3)
revolve(b, [(0, -.045), (.045, -.045), (.050, -.03), (.050, .0), (.03, .012), (0, .012)], STEEL, T3(0, 0, -.195), 18, closed=False)
sweep(b, smooth([Vector(p) for p in ((0, 0, -.18), (0, 0, -.27), (0, .040, -.33), (0, .058, -.40), (0, 0, -.47), (0, -.07, -.43), (0, -.085, -.37))], 6), .022, STEEL, 14)
fin(b, "Crane_Hook_Mesh", hook)
emp("Crane_Hook_Load", (0, 0, -.44), parent=hook)
blk("Collision_Crane_Hook", T3(0, 0, -.22), (.20, .32, .54), hook)
clip_("Crane_Travel", bridge, [(1, (0, 20.6, 0)), (140, (0, 30.4, 0))])
clip_("Crane_Cross", trolley, [(1, (6.4, 0, RZ_ - .215)), (110, (10.1, 0, RZ_ - .215))])
LOW = 5.4
kit.clip("Crane_Lower", cable, "scale", [(1, (1, 1, DROP)), (120, (1, 1, LOW))], True)
kit.clip("Crane_Lower", hook, "location", [(1, (0, 0, .10 - DROP)), (120, (0, 0, .10 - LOW))], True)

# ================================================================ the gantry: a stair on wheels with a bridge that reaches over the craft's back, to its hatch and its engines
G_ = Vector((11.5, 20.9, 0))
gantry = piv("Gantry", G_)
b = bmesh.new()
GT = 4.05                                        # the height of its deck
for x in (-1.2, 1.2):
    for y in (-.9, .9):
        beam(b, (x, y, .30), (x, y, GT - .12), .10, .10, ORANGE, .010, X)
        revolve(b, [(0, -.035), (.10, -.035), (.13, -.028), (.135, 0), (.13, .028), (.10, .035), (0, .035)], [STEEL, RUBBER, RUBBER, RUBBER, RUBBER, STEEL], T3(x, y, .136) @ Matrix.Rotation(math.radians(90), 4, "Y"), 24, closed=False)
        rounded(b, T3(x, y, .27), (.13, .16, .06), STEEL, .010, 2)
    beam(b, (x, -.9, .42), (x, .9, .42), .08, .10, ORANGE, .010)
    sweep(b, [Vector((x, -.9, .5)), Vector((x, .9, GT - .3))], .022, STEEL, 10)
for y in (-.9, .9):
    beam(b, (-1.2, y, .42), (1.2, y, .42), .08, .10, ORANGE, .010)
sweep(b, [Vector((-1.2, .9, .5)), Vector((1.2, .9, GT - .3))], .022, STEEL, 10)
for x in (-1.22, 1.22):                          # the two beams of the deck run on over the craft
    beam(b, (x, -1.0, GT - .10), (x, 3.0, GT - .10), .10, .16, ORANGE, .012)
    sweep(b, [Vector((x, .9, GT - 1.1)), Vector((x, 2.2, GT - .18))], .030, ORANGE, 10)
for j in range(4):
    rounded(b, T3(0, -.5 + j * 1.0, GT - .010), (2.50, .985, .026), STEEL, .005, 1)
rail(b, [(-1.20, -.98, GT), (-1.20, 2.95, GT), (1.20, 2.95, GT), (1.20, .0, GT)], 1.3, "x", solid=False)
n = 15
for k in range(1, n):                            # its stairs climb along the side, toward the mouth
    z = GT - GT * k / n
    x = 1.30 + .24 * (k - .5)
    rounded(b, T3(x, -.52, z - .014), (.25, .80, .028), STEEL, .005, 1)
for y in (-.94, -.10):
    p, q = Vector((1.24, y, GT - .12)), Vector((1.30 + .24 * (n - 1), y, .14))
    rounded(b, along(p, q), ((q - p).length, .026, .20), ORANGE, .006, 1)
    sweep(b, smooth([p + Z * 1.15, p + Z * 1.12 + X * .08, q + Z * 1.0, q + Z * .95 + X * .05], 3), .020, kit.BRONZE, 10)
    for t in (.02, .34, .66, .97):
        c = p.lerp(q, t)
        sweep(b, [c, c + Z * (1.13 - .13 * t)], .016, STEEL, 8)
for y in (-.3,):
    rounded(b, T3(0, 2.1, GT + .22), (.62, .36, .40), kit.BLUE, .02, 3)                        # a tool box that stays up there
    sweep(b, smooth([Vector((-.12, 2.1, GT + .42)), Vector((-.11, 2.1, GT + .47)), Vector((.11, 2.1, GT + .47)), Vector((.12, 2.1, GT + .42))], 4), .010, kit.DARK, 8)
fin(b, "Gantry_Mesh", gantry)
blk("Collision_Gantry_Deck", T3(0, 1.0, GT - .09), (2.5, 4.0, .18), gantry)
for x in (-1.2, 1.2):
    for y in (-.9, .9):
        blk(kit.count("Collision_Gantry_Leg"), T3(x, y, GT / 2), (.14, .14, GT), gantry)
for m_, s_ in ((T3(-1.2, 1.0, GT + .55), (.06, 3.95, 1.1)), (T3(0, 2.95, GT + .55), (2.4, .06, 1.1)), (T3(1.2, 1.48, GT + .55), (.06, 2.95, 1.1)), (T3(0, -.98, GT + .55), (2.4, .06, 1.1))):
    blk(kit.count("Collision_Gantry_Rail"), m_, s_, gantry)
b = bmesh.new()
rail(b, [(-1.20, -.98, GT), (1.20, -.98, GT)], 1.3, "x", solid=False)
fin(b, "Gantry_Back_Rail", gantry)
kit.convex("Collision_Gantry_Stairs", [turned_over((x, y, z)) for y in (-.94, -.10) for x, z in ((1.24, GT), (1.24, GT - .25), (1.30 + .24 * (n - 1) + .15, 0), (1.30 + .24 * (n - 1) + .15, .03))], gantry)
emp("Interact_Gantry", (0, 1.0, 1.1), -Y, gantry)
clip_("Gantry_Roll", gantry, [(1, G_), (150, G_ + Vector((0, 5.55, 0)))])

# ================================================================ the boom: power, air and water for the hatch in the craft's side
POST = Vector((8.35, 25.15, 0))
b = bmesh.new()
rounded(b, Matrix.Translation(POST + Z * .012), (.60, .60, .024), STEEL, .008, 1)
revolve(b, [(0, .02), (.15, .02), (.15, .9), (.11, .96), (.11, 2.95), (.13, 2.97), (.13, 3.05), (0, 3.05)], GOLD, Matrix.Translation(POST), 28, closed=False)
M = Matrix.Translation(POST)
rounded(b, M @ T3(0, -.19, 1.25), (.36, .18, .56), kit.PALE, .016, 2)
for k, c in enumerate((kit.FIELD, kit.PEARL, kit.RED)):
    kit.button(b, M @ facing((-.10 + .10 * k, -.281, 1.38), -Y), .022, c)
fin(b, "Boom_Post")
blk("Collision_Boom_Post", M @ T3(0, 0, 1.5), (.34, .34, 3.0))
boom = piv("Boom", POST + Z * 3.05)
b = bmesh.new()
revolve(b, [(0, 0), (.12, 0), (.12, .16), (.10, .18), (0, .18)], STEEL, Matrix(), 24, closed=False)
beam(b, (-.1, 0, .09), (2.35, 0, .09), .10, .14, GOLD, .012)
sweep(b, [Vector((0, 0, .16)), Vector((0, 0, .62)), Vector((1.9, 0, .17))], .014, STEEL, 8)
for k, c in enumerate((RUBBER, STRAP[1], kit.BRONZE)):                                            # three hoses, each with its own head
    y = -.07 + .07 * k
    pts = smooth([Vector(p) for p in ((.05, y, -.05), (.25, y, .01), (1.2, y * 1.3, -.04), (2.15, y * 1.4, -.03), (2.42, y * 1.5, -.20), (2.45, y * 1.5, -.80 - .08 * k))], 6)
    sweep(b, pts, .020 - .003 * k, c, 10)
    revolve(b, [(0, 0), (.034, 0), (.034, .09), (.026, .12), (0, .12)], STEEL, Matrix.Translation(pts[-1] - Z * .10), 18, closed=False)
    revolve(b, [(.035, .02), (.040, .025), (.040, .065), (.035, .07)], c, Matrix.Translation(pts[-1] - Z * .10), 18, closed=False)
fin(b, "Boom_Mesh", boom)
emp("Boom_End", (2.45, 0, -.95), (0, 1, 0), boom)
kit.clip("Boom_Swing", boom, "rotation_euler", [(1, (0, 0, 0)), (90, (0, 0, math.radians(-42)))])
b = bmesh.new()                                  # a low step to stand on below the hatch
M = T3(6.6, 23.4) @ kit.RZ(12)
for k in range(3):
    rounded(b, M @ T3(0, .28 * k, .23 * (k + 1)), (.72, .30, .035), STEEL, .006, 1)
for s in (-1, 1):
    loft(b, [[M @ Vector((s * .35 + w, y, z)) for y, z in ((-.16, 0), (-.16, .22), (.40, .70), (.72, .70), (.72, 0))] for w in (-.012, .012)], ORANGE)
fin(b, "Step")
blk("Collision_Step", M @ T3(0, .28, .35), (.74, .9, .70))

# ================================================================ the bench at the bow: where the craft is kept alive
b = bmesh.new()
W0 = Y0 + .034
M = T3(5.6, W0 + .44) @ kit.RZ(180)              # its user looks at the bow wall
rounded(b, M @ T3(0, 0, .90), (4.2, .80, .07), TIMBER, .010, 2)
for s in (-1, 0, 1):
    rounded(b, M @ T3(s * 1.95, 0, .43), (.07, .68, .86), STEEL, .008, 1)
rounded(b, M @ T3(0, 0, .22), (4.0, .66, .030), STEEL, .006, 1)
for k, (x, c) in enumerate(((-1.5, kit.PALE), (-.8, kit.BLUE), (.5, kit.PALE), (1.2, ORANGE))):
    rounded(b, M @ T3(x, 0, .235 + .17), (.56, .56, .34), c, .02, 2)
r_ = facing((5.6, W0, 1.68), Y)
rounded(b, r_ @ T3(0, 0, .010), (4.0, .96, .020), GUARD, .006, 1)
for k in range(17):
    u, l = -1.8 + .225 * k, (.34, .30, .26, .22, .18, .40, .24, .30, .20, .36, .28)[k % 11]
    sweep(b, smooth([r_ @ Vector(p) for p in ((u, .36, .02), (u, .36, .05), (u, .38, .065))], 3), .005, kit.BRONZE, 6)
    if k in (6, 13):
        continue
    sweep(b, [r_ @ Vector((u, .34, .045)), r_ @ Vector((u, .34 - l * .55, .045))], .008, STEEL, 8)
    rounded(b, r_ @ T3(u, .34 - l * .78, .045), (.030, l * .46, .030), (kit.RED, TIMBER, kit.BLUE)[k % 3], .008, 2)
    if k % 4 == 1:
        rounded(b, r_ @ T3(u, .35, .045), (.12, .045, .040), STEEL, .008, 2)
q = M @ T3(-.75, 0, .935)                        # one of the craft's feet, open for its bearing. It sticks in the cold
rounded(b, q @ T3(0, 0, .035), (.46, .40, .07), STEEL, .020, 3)
revolve(b, [(0, .07), (.10, .07), (.10, .12), (.055, .15), (.055, .34), (.075, .35), (.075, .40), (0, .40)], [STEEL, STEEL, kit.BRONZE, kit.PEARL, STEEL, STEEL, STEEL], q, 28, closed=False)
for k in range(5):
    revolve(b, [(.022, 0), (.034, 0), (.034, .012), (.022, .012)], kit.BRONZE, M @ T3(-.30 + .085 * k, -.12 + .03 * (k % 2), .936), 18)
q = M @ T3(1.35, 0, .935)
kit.cloth(b, [[q @ Vector((-.42 + .84 * u, -.30 + .56 * v, .012 + .05 * math.sin(3 * u) * math.sin(3 * v) + .010 * math.sin(11 * u + 5 * v))) for v in np.linspace(0, 1, 14)] for u in np.linspace(0, 1, 18)], .020, home.LINEN)          # the suit that is out of its locker
kit.ball(b, q @ T3(-.10, .06, .16), (.145, .16, .15), kit.PEARL, 24)
rounded(b, q @ T3(-.10, -.085, .165), (.20, .06, .12), kit.DARK, .03, 3)
g = M @ T3(-2.0, .20, .935)
sweep(b, smooth([g @ Vector(p) for p in ((0, 0, 0), (0, 0, .42), (.06, -.05, .52), (.55, -.16, .50))], 5), .010, kit.BRONZE, 10)
revolve(b, [(.02, .06), (.045, .055), (.080, 0), (.077, 0), (.040, .045), (0, .048)], [kit.BLUE, kit.BLUE, kit.BLUE, kit.LIT, kit.LIT], Matrix.Translation(g @ Vector((.57, -.165, .435))), 24, closed=False)
BENCH_LAMP = g @ Vector((.57, -.165, .425))
fin(b, "Workbench")
blk("Collision_Workbench", M @ T3(0, 0, .47), (4.2, .80, .94))
b = bmesh.new()                                  # a spare engine nozzle on its cart, and a chest with drawers
M = T3(16.1, 20.0) @ kit.RZ(34)
rounded(b, M @ T3(0, 0, .26), (1.25, .95, .06), STEEL, .010, 2)
for x in (-.5, .5):
    for y in (-.36, .36):
        revolve(b, [(0, -.025), (.07, -.025), (.10, -.018), (.103, 0), (.10, .018), (.07, .025), (0, .025)], [STEEL, RUBBER, RUBBER, RUBBER, RUBBER, STEEL], M @ T3(x, y, .104) @ Matrix.Rotation(math.radians(90), 4, "X"), 20, closed=False)
        sweep(b, [M @ Vector((x, y, .24)), M @ Vector((x, y, .12))], .018, STEEL, 8)
revolve(b, [(.16, .30), (.30, .31), (.33, .36), (.27, .52), (.22, .70), (.25, .90), (.34, 1.14), (.325, 1.14), (.235, .90), (.20, .70), (.25, .52)], [STEEL, STEEL, kit.SHADE, kit.BRONZE, kit.BRONZE, kit.SHADE, kit.SHADE, kit.DARK, kit.DARK, kit.DARK], M, 40, closed=False)
for z in (.42, .98):
    revolve(b, [(.30 if z < .5 else .285, z - .014), (.335 if z < .5 else .30, z - .014), (.335 if z < .5 else .30, z + .014), (.30 if z < .5 else .285, z + .014)], STRAP[0], M, 36)
sweep(b, smooth([M @ Vector(p) for p in ((-.62, -.30, .28), (-.70, -.30, .9), (-.70, -.24, .98), (-.70, .24, .98), (-.70, .30, .9), (-.62, .30, .28))], 4), .016, kit.BRONZE, 12)
fin(b, "Spare_Nozzle")
blk("Collision_Spare_Nozzle", M @ T3(0, 0, .58), (1.35, .98, 1.16))
b = bmesh.new()                                  # pipes, and the hose drum
AFT = Y1 - .034
for z, r0, m in ((5.38, .055, STEEL), (5.24, .035, kit.BRONZE), (5.13, .035, kit.BLUE)):
    for y, s, xs in ((AFT, -1, (DX1 + .3, 20.9)), (W0, 1, (11.2, 15.2))):
        sweep(b, [Vector((xs[0], y + s * .10, z)), Vector((xs[1], y + s * .10, z))], r0, m, 14)
for y, s, xs in ((AFT, -1, (DX1 + .3, 20.9)), (W0, 1, (11.2, 15.2))):
    for x in np.arange(xs[0] + .25, xs[1], 1.9):
        rounded(b, T3(x, y + s * .012, 5.25), (.07, .024, .46), kit.SHADE, .006, 1)
for x, z in ((14.6, 5.24), (15.5, 5.13)):
    m = kit.BRONZE if z > 5.2 else kit.BLUE
    sweep(b, smooth([Vector((x, AFT - .10, z)), Vector((x, AFT - .10, z - .12)), Vector((x, AFT - .10, 2.4)), Vector((x, AFT - .10, 1.55))], 3), .035, m, 12)
    revolve(b, [(0, -.07), (.055, -.06), (.065, 0), (.055, .06), (0, .07)], STEEL, T3(x, AFT - .10, 1.50), 20, closed=False)
    q = T3(x, AFT - .165, 1.50) @ Matrix.Rotation(math.radians(90), 4, "X")
    revolve(b, [(.085, -.010), (.095, 0), (.085, .010), (.075, 0)], kit.RED, q, 28)
    for t in range(3):
        sweep(b, [q @ Vector((.082 * math.cos(2.1 * t), .082 * math.sin(2.1 * t), 0)), q.translation], .008, kit.RED, 6)
M = T3(16.6, AFT, .80)
for k in range(5):
    R_ = .36 - .004 * k
    sweep(b, [M @ Vector((R_ * math.cos(t), -.06 - .036 * k, R_ * math.sin(t))) for t in np.linspace(0, math.tau, 29)], .016, RUBBER, 8)
revolve(b, [(0, 0), (.32, 0), (.32, .22), (.40, .22), (.40, .235), (.10, .235), (.08, .26), (0, .26)], STEEL, M @ Matrix.Rotation(math.radians(90), 4, "X"), 32, closed=False)
a, c = Vector((U1 - .25, Y1 - .12, 1.35)), Vector((17.6, Y1 - .12, 1.35))           # the line that people clip on to when the doors are open
sweep(b, [a, c], .006, STEEL, 6)
for p in (a, c, a.lerp(c, .5)):
    rounded(b, Matrix.Translation(p + Y * .040), (.07, .10, .07), GOLD, .010, 2)
for k, u in enumerate((.18, .32, .70)):
    p = a.lerp(c, u)
    sweep(b, smooth([p, p + Vector((.01, -.03, -.10)), p + Vector((.07, -.05, -.62)), p + Vector((-.05, -.05, -.95 - .1 * k)), p + Vector((-.10, -.045, -.55))], 5), .008, STRAP[(0, 2, 0)[k]], 8)
    rounded(b, Matrix.Translation(p - Z * .03), (.025, .05, .09), GOLD, .008, 2)
fin(b, "Pipes")

# ================================================================ what goes along on the next errand, in files of trade/ that tools/plant_in.py sets in
for name, file, x, y, z, turn in (("Load_Next_01", "human_crate_l", 13.1, 39.9, 0, 0), ("Load_Next_02", "human_crate_m", 13.0, 39.9, .9, 6), ("Load_Next_03", "crate_cold", 14.9 - .75, 39.95, 0, -5)):
    e = emp(name, (x, y, z), (math.sin(math.radians(turn)), -math.cos(math.radians(turn)), 0))
    e["model"] = f"trade/containers/{file}.glb"
blk("Collision_Load_Next_01", T3(13.1, 39.9, .75), (1.2, .8, 1.5))
blk("Collision_Load_Next_03", T3(14.15, 39.95, .3), (.8, .6, .6))

# ================================================================ markers, then everything moves to the model's own origin
pad = emp("Pad_01", (PAD[0], PAD[1], 0), X)
pad["clear_m"] = 6.5
emp("Entry_01", (2.9, 38.0, LEVEL), X)
emp("Stand_Board", (5.2, PAD[1], 0), X)          # a team gathers here, at the foot of the ramp
emp("Stand_Home", (3.9, 24.6, 0), -X)            # before the painted wall
for k, (x, y, z, d) in enumerate(((4.6, 36.3, LEVEL, (1, -.6, 0)), (7.9, 39.95, LEVEL, -Y), (6.8, 39.35, 0, Y), (9.0, 39.35, 0, Y), (3.2, 39.0, 0, -X), (4.9, 18.7, 0, -Y), (6.5, 18.7, 0, -Y), (10.6, 26.2, 0, Y), (17.9, 26.0, 0, -X), (17.2, 36.0, 0, X))):
    emp(f"Stand_{k + 1:02d}", (x, y, z), d)
kit.empty("Ship_Origin", (0, 0, 4.3), (0, -1, 0))
for o in root.children:
    o.location -= MID
for ob, prop, keys in [v for n in kit.CLIPS for v in kit.CLIPS[n]]:
    if prop == "location" and ob.parent is root:
        for tr in ob.animation_data.nla_tracks:
            for fc in tr.strips[0].action.fcurves:
                if fc.data_path == "location":
                    for kp in fc.keyframe_points:
                        for h in (kp.co, kp.handle_left, kp.handle_right):
                            h[1] -= MID[fc.array_index]
        keys[:] = [(f, tuple(Vector(v) - MID)) for f, v in keys]
bpy.context.view_layer.update()
kit.tidy(root)
solid_room.close(root, also=[(-x + 11.5, y - 29, z) for x in (4, 5.2, 9, 14.8, 18, 20) for y in (21.6, 23.2, 26, 31, 35, 37.6, 40) for z in (1.2, 1.8, LEVEL + 1.7)])
glass.part(root, {"Console_Bay": "Bay"}, lambda u, v: next(k for k, (x, y, w, h) in PANES.items() if x <= u <= x + w and y <= 1 - v <= y + h), "Display bay")
big = lambda n, a=.2: [p for p in room_lamps.glowing(n, "Cabin light") if p.area > a]     # noqa: E731
lamps.add("Bay", big("BayLights", .5), 1900, color=(1, .955, .90), alert="dim", toward=-Z, cone=150)
lamps.add("Home", big("HomeLights"), 300, color=home.WARM, alert="dim", toward=(.45, 0, -1), cone=150)
lamps.add("Suits", big("SuitLights", .1), 170, color=home.WARM, alert="dim", toward=(0, .25, -1), cone=150)
lamps.add("Gear", big("Gear", .1), 120, color=home.WARM, alert="dim", toward=-Z, cone=150)
lamps.add("Walk", big("GalleryTopLights", .1), 200, color=home.WARM, alert="dim", toward=(-.3, 0, -1), cone=150)
for area, p, n, w in (("Bench", turned_over(BENCH_LAMP) - MID, "Workbench", 30), ("Desk", DESK_LAMP - MID, "Console_Bay", 20)):
    lamps.add(area, room_lamps.Patch(*(np.array(v) for v in ([tuple(p)], [(0, 0, -1)], [.02])), n + "/Cabin light"), w, color=home.WARM, shape="disc", toward=-Z, sizes=(.14, .14), cone=110)
ready = [q for q in room_lamps.glowing("Fittings", "Emergency light") if q.area > .006]
lamps.add("Emergency", ready, 60 * len(ready), toward=lambda q: (q.normal[0], q.normal[1], -.35), **home.battery)
kit.seats()
for n, p in enumerate(STOOLS):
    kit.empty(kit.count("Seat"), p - MID, (0, -1, 0))
lamps.report()
kit.export(root, os.path.join(OUT, "common_resolve_cargo_02.glb"))
