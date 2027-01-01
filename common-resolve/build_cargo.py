"""The cargo bay of the Common Resolve: the port hangar, 8.4 m high, where the shuttle stands between the things that the ship carries for other people.

    python tools/run_blender.py common-resolve/build_cargo.py      writes common_resolve_cargo.glb; then tools/finish.py, and tools/plant_in.py, which sets the crates in

Everything here is laid out in the ship's own x and y, with z from the bay's floor; Ship_Origin says where the ship's origin lies. The mouth, its field and its doors belong
to the ship's model. Pad_01 is where the craft stands, its nose to the field: the game puts it there.
Crates are nodes Load_<owner>_<nn> that name a file of trade/. Each stands in a field that is painted on the floor and belongs to one owner; one field is kept free.
Load_Nobodys and Load_Broken_Seal are two groups for stories. They rest hidden ("shown": false) until a story brings them aboard.
Clips: Crane_Travel (the bridge along its rails), Crane_Cross (the trolley along the bridge), Crane_Lower (the hook), Hoist_Raise (the platform from the floor to the gallery).
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]

X0, X1, Y0, Y1, H = 1.7, 21.3, 17.0, 41.0, 8.4
BOW = [(X0, Y0), (15.4, Y0), (X1, 21.0)]
MOUTH = (22.4, 38.4, .50, 8.10)
RING = (12.6, 30.4, 6.7)                         # where the craft stands
FIELDS = {1: (5.2, 17.6, 8.2, 20.5), 2: (8.5, 17.6, 11.2, 20.5), 3: (11.5, 17.6, 14.4, 20.5), 4: (8.0, 38.2, 10.9, 40.6), 5: (11.2, 38.2, 13.9, 40.6), 6: (14.9, 20.2, 17.6, 22.6)}      # each field is one owner's
LEVEL = 3.3                                      # the gallery above the floor
FLOOR_PX = 168                                   # of the painted floor, for each meter
PLAN, TIDE, NOTE, SHIFT, NUMBER, NOSE = (0, 0, 1400, 1000), (1400, 0, 700, 1000), (2100, 0, 460, 620), (2100, 620, 460, 380), (0, 1000, 1800, 420), (1800, 1000, 760, 420)
SHEET = (2560, 1420)


def draw(floor, papers):
    """The floor as years of work have left it, and what hangs on the walls."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    font = lambda n, h: ImageFont.truetype(n, h)     # noqa: E731
    bold, hand = "bahnschrift.ttf", "C:/Windows/Fonts/segoepr.ttf"
    k = FLOOR_PX
    W, D = round((X1 - X0) * k), round((Y1 - Y0) * k)
    at = lambda x, y: ((x - X0) * k, D - (y - Y0) * k)     # noqa: E731
    rng, rnd = np.random.default_rng(4), random.Random(4)
    lay = Image.new("RGBA", (W, D), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    white, gold, red, blue = (214, 218, 220, 235), (214, 152, 40, 235), (190, 54, 34, 235), (90, 160, 250, 245)
    line = lambda pts, c, w: d.line([at(*p) for p in pts], fill=c, width=round(w * k), joint="curve")     # noqa: E731
    x, y, r = RING
    d.ellipse((*at(x - r, y + r), *at(x + r, y - r)), outline=gold, width=round(.10 * k))
    for q in range(72):                          # the ring is hatched: nothing stands in it but the craft
        a, b = math.radians(5 * q), math.radians(5 * q + 2.2)
        if q % 2:
            d.polygon([at(x + math.cos(t) * s, y + math.sin(t) * s) for t, s in ((a, r + .05), (b, r + .05), (b + .02, r + .32), (a + .02, r + .32))], fill=gold)
    line([(x + 1.5, y), (X1, y)], white, .12)    # the way out, and where the wheels go
    for s in (-1, 1):
        line([(x - 2.5, y + 2.2 * s), (x + 2.5, y + 2.2 * s)], white, .05)
        for q in (-2.5, 2.5):
            line([(x + q, y + 1.7 * s), (x + q, y + 2.7 * s)], white, .05)
    for q in range(34):                          # behind this line a person hangs on a tether when the doors are open
        a, b = 21.4 + q * .58, 21.4 + q * .58 + .34
        if b < Y1:
            d.polygon([at(18.95, a), at(18.95, b), at(19.2, b + .20), at(19.2, a + .20)], fill=red)
    line([(18.95, 21.2), (18.95, 41)], red, .03)
    line([(19.2, 21.2), (19.2, 41)], red, .03)
    for n, (a, b, c, e) in FIELDS.items():
        line([(a, b), (c, b), (c, e), (a, e), (a, b), (c, b)], white if n != 6 else blue, .09)
        f = font(bold, round(.62 * k))
        p = at((a + c) / 2, e + .48 if e < 30 else b - .48)
        d.text(p, str(n), font=f, fill=white if n != 6 else blue, anchor="mm")
    line([(4.75, 17.1), (4.75, 41)], white, .05)                # a street for people, from the foot of the stairs past the hoist
    a, b, c, e = 4.35, 38.0, 7.0, 40.95          # under the hoist
    for q in range(-20, 30):
        p0, p1 = (a + q * .28, b), (a + q * .28 + (e - b), e)
        t0, t1 = max(0, (a - p0[0]) / (e - b)), min(1, (c - p0[0]) / (e - b))
        if t1 > t0:
            line([(p0[0] + t0 * (e - b), b + t0 * (e - b)), (p0[0] + t1 * (e - b), b + t1 * (e - b))], gold, .09)
    d.arc((*at(18 - 3.2, 41 + 3.2), *at(18 + 3.2, 41 - 3.2)), 0, 360, fill=(150, 90, 60, 150), width=round(.05 * k))             # somebody plays here when the bay is empty
    line([(16.9, 41), (16.9, 37.4), (19.1, 37.4), (19.1, 41)], (150, 90, 60, 150), .05)
    worn = np.asarray(lay).astype(np.float32)
    small = lambda n, s: np.asarray(Image.fromarray((rng.random((D // n + 1, W // n + 1)) * 255).astype(np.uint8)).resize((W, D), Image.BICUBIC)).astype(np.float32) / 255 * s     # noqa: E731
    wear = small(6, .5) + small(26, .35) + small(150, .55)
    alpha = worn[..., 3] / 255 * np.clip((1.02 - wear) * 3.4, .10, 1)
    base = np.array((92, 97, 102), np.float32)[None, None] * (.90 + .13 * small(300, 1) + .05 * small(40, 1) + .05 * small(2, 1))[..., None]
    for i in range(0, 10):                       # each plate has come from another sheet
        for j in range(0, 12):
            base[round(j * 2 * k):round((j + 1) * 2 * k), round(i * 2 * k):round((i + 1) * 2 * k)] *= rng.uniform(.93, 1.05)
    img = Image.fromarray(np.clip(base * (1 - alpha[..., None]) + worn[..., :3] * .80 * alpha[..., None], 0, 255).astype(np.uint8))
    marks = Image.new("L", (W, D), 0)            # bright scrapes, where the corners of heavy things turn
    m = ImageDraw.Draw(marks)
    for n, (a, b, c, e) in FIELDS.items():
        for q in range(46):
            cx, cy = rnd.uniform(a - .6, c + .6), (e + rnd.uniform(-.5, 1.3)) if e < 30 else (b - rnd.uniform(-.5, 1.3))
            rr, t0 = rnd.uniform(.4, 1.9), rnd.uniform(0, 360)
            m.arc((*at(cx - rr, cy + rr), *at(cx + rr, cy - rr)), t0, t0 + rnd.uniform(8, 46), fill=rnd.randrange(40, 200), width=rnd.choice((1, 1, 2, 3)))
    for q in range(90):
        cx, cy, t = rnd.uniform(3, 20), rnd.uniform(18, 40.5), rnd.uniform(0, math.tau)
        l = rnd.uniform(.1, 1.1)
        m.line([at(cx, cy), at(cx + l * math.cos(t), cy + l * math.sin(t))], fill=rnd.randrange(30, 150), width=rnd.choice((1, 1, 2)))
    dark = Image.new("L", (W, D), 0)             # rubber, oil, and where the gear comes down
    m2 = ImageDraw.Draw(dark)
    for q in range(26):
        x0, y0, t = rnd.uniform(5, 18), rnd.choice((21.6, 22.4, 23.2, 37.3)) + rnd.uniform(-.5, .5), rnd.uniform(-.15, .15)
        rr = rnd.uniform(4, 9)
        for s in (0, .62):
            m2.arc((*at(x0 - rr, y0 + 2 * rr + s), *at(x0 + rr, y0 + s)), 70 + t * 60, 70 + t * 60 + rnd.uniform(12, 40), fill=rnd.randrange(20, 60), width=round(.055 * k))
    for s in (-1, 1):
        for q in (-2.5, 2.5):
            for p in range(7):
                u, v, rr = x + q + rnd.uniform(-.2, .2), y + 2.2 * s + rnd.uniform(-.2, .2), rnd.uniform(.16, .34)
                m2.ellipse((*at(u - rr, v + rr), *at(u + rr, v - rr)), fill=rnd.randrange(50, 110))
    dark = dark.filter(ImageFilter.GaussianBlur(5))
    img = Image.composite(Image.new("RGB", (W, D), (186, 192, 196)), img, marks)
    img = Image.composite(Image.new("RGB", (W, D), (24, 25, 27)), img, dark)
    img.save(floor, quality=90)

    sheet = Image.new("RGB", SHEET, (226, 228, 226))
    d = ImageDraw.Draw(sheet)
    ink, grey, warn, good = (30, 38, 52), (118, 126, 138), (190, 54, 34), (36, 130, 84)
    a, b, w, h = PLAN
    d.rectangle((a, b, a + w, b + 130), fill=(24, 52, 104))
    d.text((a + 46, b + 65), "Whose it is, and who is waiting", font=font(bold, 74), fill=(238, 240, 242), anchor="lm")
    rows = (("1", "Ship's stores", "nobody has to wait for these"), ("2", "Seed, cloth, a clock", "a town that plants in nine days"), ("3", "Medicine, keep cold", "FIRST OFF. Call ahead, they meet us"),
            ("4", "Titanium, from the rock we cut", "the yard, whenever we pass"), ("5", "Glass and tea", "a wedding"), ("6", "Kept free", "the captain's order. Ask him, not me"))
    for q, (n, t, s) in enumerate(rows):
        y_ = b + 150 + 138 * q
        d.rectangle((a + 30, y_, a + w - 30, y_ + 126), fill=(244, 245, 244))
        d.text((a + 92, y_ + 63), n, font=font(bold, 104), fill=(24, 52, 104), anchor="mm")
        d.text((a + 170, y_ + 40), t, font=font(bold, 58), fill=ink, anchor="lm")
        d.text((a + 172, y_ + 94), s, font=font(hand, 42), fill=warn if q == 2 else (40, 60, 120), anchor="lm")
    a, b, w, h = TIDE                            # three pictures: line, hook, doors
    d.rectangle((a, b, a + w, b + h), fill=(238, 222, 190))
    d.rectangle((a, b, a + w, b + 120), fill=warn)
    d.text((a + w / 2, b + 60), "Doors open: clip on", font=font(bold, 62), fill=(250, 246, 240), anchor="mm")
    for q in range(8):
        d.polygon([(a + 350 + 0, b + 170 + 100 * q), (a + 380, b + 170 + 100 * q), (a + 380, b + 225 + 100 * q), (a + 350, b + 225 + 100 * q)], fill=warn)
    d.ellipse((a + 130, b + 330, a + 230, b + 430), fill=ink)
    d.rounded_rectangle((a + 120, b + 440, a + 240, b + 700), 30, fill=ink)
    for s in (0, 66):
        d.rounded_rectangle((a + 120 + s, b + 660, a + 174 + s, b + 900), 20, fill=ink)
    d.line([(a + 180, b + 560), (a + 90, b + 620), (a + 40, b + 420), (a + 40, b + 250)], fill=(206, 128, 24), width=16, joint="curve")
    d.ellipse((a + 16, b + 200, a + 64, b + 252), outline=(206, 128, 24), width=14)
    d.rectangle((a + 600, b + 190, a + 650, b + 400), fill=grey)
    d.rectangle((a + 600, b + 720, a + 650, b + 930), fill=grey)
    for q in range(3):
        y_ = b + 480 + 80 * q
        d.line([(a + 440, y_), (a + 640, y_)], fill=ink, width=12)
        d.polygon([(a + 640, y_ - 24), (a + 640, y_ + 24), (a + 686, y_)], fill=ink)
    a, b, w, h = NOTE
    d.rectangle((a, b, a + w, b + h), fill=(250, 236, 150))
    d.multiline_text((a + 34, b + 40), "Hook swings\nto the LEFT.\nIt always has.\n\nDon't stand\nthere.  - R.", font=font(hand, 58), fill=(30, 34, 60), spacing=10)
    a, b, w, h = SHIFT
    d.rectangle((a, b, a + w, b + h), fill=(240, 240, 236))
    d.multiline_text((a + 30, b + 30), "Who took the\ngood broom?\n\n(It is back. Thanks)", font=font(hand, 40), fill=(150, 40, 30), spacing=8)
    a, b, w, h = NUMBER                          # painted straight on the wall
    d.rectangle((a, b, a + w, b + h), fill=(172, 180, 188))
    d.text((a + w / 2, b + h / 2 + 10), "CARGO 1", font=font(bold, 400), fill=(24, 52, 104), anchor="mm")
    a, b, w, h = NOSE
    d.rectangle((a, b, a + w, b + h), fill=(214, 152, 40))
    d.multiline_text((a + w / 2, b + h / 2), "Hoist moves.\nLook up, look down.", font=font(bold, 78), fill=(24, 24, 26), anchor="mm", align="center", spacing=18)
    sheet.save(papers, quality=92)


if __name__ == "__main__" and "bpy" not in sys.modules:
    try:
        import bpy  # noqa: F401
    except ImportError:
        draw(*sys.argv[1:3])
        sys.exit()

import subprocess  # noqa: E402
import tempfile  # noqa: E402

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402

import build_officer_quarters as home  # noqa: E402
import interior_kit as kit  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from interior_kit import T3, Matrix, Vector, X, Y, Z, block, clip, convex, empty, facing, finish, flat_at, loft, pivot, revolve, rounded, smooth, sweep  # noqa: E402, F401

OUT = os.environ.get("HALLS_OUT", HERE)
MID = Vector((11.5, 29, 0))                      # the middle of the room in the ship's x and y: it becomes the origin of the model
rnd = random.Random(8)
home.begin("CommonResolveCargo")
root, lamps, LINEN, WOOL = home.root, home.lamps, home.LINEN, home.WOOL
pics = [os.path.join(tempfile.gettempdir(), f"common_resolve_cargo_{n}.jpg") for n in ("floor", "papers")]
subprocess.run(["python", os.path.abspath(__file__), *pics], check=True)


def printed(name, file, rough, metal=0):
    k = kit.add(kit.material(name, (.5, .5, .5), metal, rough))
    kit.picture(k, bpy.data.images.load(file), "Base Color")
    return k


def dressed(name, set_, color, rough, metal, deep=.6):
    m = kit.material(name, color, metal, rough)
    home.materials.dress(m, set_, color, rough, metal, deep)
    return kit.add(m)


DECK, SHEETS = printed("Display cargo floor", pics[0], .52, .25), printed("Display cargo papers", pics[1], .8)
STEEL = dressed("Bay steel", "brushed", (.155, .165, .175), .50, .55)
PLATE = dressed("Bay panels", "cast", (.385, .405, .425), .62, 0, .5)
GUARD = dressed("Guard plates", "brushed", (.060, .080, .115), .45, .35)
GOLD = kit.add(kit.material("Crane yellow", (.44, .235, .030), 0, .42))
STRAP = [kit.add(kit.material("Strap " + n, c, 0, .85)) for n, c in (("red", (.24, .030, .018)), ("blue", (.030, .070, .20)), ("sand", (.30, .22, .11)))]
TIMBER = dressed("Packing wood", "brushed", (.23, .145, .075), .8, 0, .8)
RUBBER = kit.add(kit.material("Rubber", (.014, .014, .015), 0, .85))


def box(bm, m, size, mat):
    m = m if isinstance(m, Matrix) else Matrix.Translation(m)
    v = [bm.verts.new(m @ Vector((x * size[0] / 2, y * size[1] / 2, z * size[2] / 2))) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    for c in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([v[i] for i in c]).material_index = mat


def drawn(bm, pts, rect):
    lay = bm.loops.layers.uv.verify()
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    f.material_index = SHEETS
    for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[lay].uv = (rect[0] + 3 + (rect[2] - 6) * u) / SHEET[0], 1 - (rect[1] + rect[3] - 3 - (rect[3] - 6) * v) / SHEET[1]


def paper(bm, m, w, rect, lift=.004, turn=0):
    h, q = w * rect[3] / rect[2], m @ kit.RZ(turn)
    drawn(bm, [q @ Vector((x * w / 2, y * h / 2, lift)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], rect)


def beam(bm, a, b, w, h, mat, flange=.022, up=Z):
    """A steel beam with two flanges and a web, as wide as w and as high as h."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    side = d.cross(up).normalized()
    top = side.cross(d)
    M = Matrix((side, d, top)).transposed().to_4x4()
    M.translation = (a + b) / 2
    L = (b - a).length
    for s in (1, -1):
        rounded(bm, M @ T3(0, 0, s * (h / 2 - flange / 2)), (w, L, flange), mat, .004, 1)
    box(bm, M, (flange * .8, L, h - 2 * flange), mat)
    return M


# ================================================================ the floor, walls and roof
b = bmesh.new()
lay = b.loops.layers.uv.verify()
area = [*BOW, (X1, Y1), (X0, Y1)]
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


for i in range(10):                              # plates two meters wide, with a joint that one sees and hears
    for j in range(12):
        x0, y0 = X0 + 2 * i, Y0 + 2 * j
        q = clipped(x0 + GAP, y0 + GAP, min(x0 + 2, X1) - GAP, y0 + 2 - GAP)
        if len(q) < 3:
            continue
        top = [b.verts.new((x, y, 0)) for x, y in q]
        f = b.faces.new(top)
        f.material_index = DECK
        for l in f.loops:
            l[lay].uv = (l.vert.co.x - X0) / (X1 - X0), (l.vert.co.y - Y0) / (Y1 - Y0)
        low = [b.verts.new((x, y, -.012)) for x, y in q]
        for a in range(len(q)):
            f = b.faces.new((low[a], low[(a + 1) % len(q)], top[(a + 1) % len(q)], top[a]))
            f.material_index = kit.DARK
b.faces.new([b.verts.new((x, y, -.012)) for x, y in area]).material_index = kit.DARK
finish(b, "Room_Floor", recalc=False)
block("Collision_Room_Floor", T3(11.5, 29, -.15), (19.9, 24.4, .30))

WALLS = [(*BOW[:2], ()), (*BOW[1:], ()), ((X1, 21.0), (X1, Y1), ((MOUTH[0] - 21.0, MOUTH[1] - 21.0, MOUTH[2], MOUTH[3]),)), ((X1, Y1), (X0, Y1), ()), ((X0, Y1), (X0, Y0), ((Y1 - 38.75, Y1 - 37.25, LEVEL - .02, LEVEL + 2.28),))]
LEVELS = (0, 1.25, 3.20, 5.70, H)
b, back = bmesh.new(), bmesh.new()
for n, (p, q, holes) in enumerate(WALLS):
    p, q = Vector((*p, 0)), Vector((*q, 0))
    L, d = (q - p).length, (q - p).normalized()
    inward = Z.cross(d)
    M = Matrix((d, inward, Z)).transposed().to_4x4()
    M.translation = p
    cuts = sorted({0, L, *(v for h in holes for v in h[:2])})
    seams = []
    for u0, u1 in zip(cuts, cuts[1:]):
        k = max(1, round((u1 - u0) / 2.35))
        seams += [u0 + (u1 - u0) * i / k for i in range(k)]
    seams.append(L)
    up = sorted({*LEVELS, *(v for h in holes for v in h[2:])})
    up = [z for i, z in enumerate(up) if i == 0 or z - up[i - 1] > .06 or z in [v for h in holes for v in h[2:]]]
    for u0, u1 in zip(seams, seams[1:]):
        for z0, z1 in zip(up, up[1:]):
            if any(h[0] - .01 < (u0 + u1) / 2 < h[1] + .01 and h[2] - .01 < (z0 + z1) / 2 < h[3] + .01 for h in holes):
                continue
            c = M @ Vector(((u0 + u1) / 2, 0, (z0 + z1) / 2))
            f = back.faces.new([back.verts.new(M @ Vector(v)) for v in ((u0, 0, z0), (u0, 0, z1), (u1, 0, z1), (u1, 0, z0))])
            f.material_index = kit.DARK
            if z1 - z0 > .12:
                rounded(b, M @ T3((u0 + u1) / 2, .016, (z0 + z1) / 2), (u1 - u0 - .014, .032, z1 - z0 - .014), GUARD if z1 < 1.3 else PLATE, .007, 1)
                if z0 > 3 and (round(u0 * 10) + round(z0 * 10)) % 3 == 0 and z1 - z0 > 1.5:
                    kit.vent(b, flat_at(M @ facing(((u0 + u1) / 2, .033, z0 + .35), Y) @ T3(-.45, -.16)), .90, .32, 7)
        if u0 > .01:
            rounded(b, M @ T3(u0, .020, .62), (.10, .060, 1.20), STEEL, .010, 2) if not any(h[0] - .01 < u0 < h[1] + .01 and h[2] < .6 for h in holes) else None
    spans = [(0, L, 0, H)] if not holes else [(0, holes[0][0], 0, H), (holes[0][1], L, 0, H), (holes[0][0], holes[0][1], 0, holes[0][2]), (holes[0][0], holes[0][1], holes[0][3], H)]
    for i, (u0, u1, z0, z1) in enumerate(spans):
        block(f"Collision_Wall_{n + 1}{'abcd'[i]}", M @ T3((u0 + u1) / 2, -.10, (z0 + z1) / 2), (u1 - u0 + .3 * (not holes), .264, z1 - z0))
bmesh.ops.remove_doubles(back, verts=back.verts[:], dist=.0005)
back.faces.new([back.verts.new((x, y, H)) for x, y in area[::-1]]).material_index = kit.DARK
finish(back, "Room_Walls", recalc=False)
block("Collision_Ceiling", T3(11.5, 29, H + .15), (19.9, 24.4, .30))
for i in range(5):                               # the roof in wide plates, between the frames
    for j in range(5):
        x0, x1 = X0 + .05 + 3.9 * i, X0 + 3.9 * (i + 1) - .03
        y0, y1 = ((17.05, 19.25), (19.75, 23.95), (24.45, 28.65), (29.15, 33.35), (33.85, 38.05))[j]
        if j == 0 and i > 2 or j == 1 and i == 4:
            continue
        rounded(b, T3((x0 + x1) / 2, (y0 + y1) / 2, H - .016), (x1 - x0, y1 - y0, .032), PLATE, .007, 1)
    rounded(b, T3(X0 + 1.96 + 3.9 * i, 39.75, H - .016), (3.82, 2.30, .032), PLATE, .007, 1)
finish(b, "WallPlates")
FRAMES = (19.5, 24.2, 28.9, 33.6, 38.3)
b = bmesh.new()
for y in FRAMES:                                 # the ship's own frames come through the room
    end = min(X1, 15.4 + (y - .25 - 17) * 5.9 / 4) - .04
    beam(b, (X0 + .04, y, H - .26), (end, y, H - .26), .34, .45, STEEL, .030)
    for x in np.arange(X0 + 1.6, end - .5, 1.95):
        box(b, T3(x, y, H - .26), (.016, .30, .39), STEEL)
    for x, s in ((X0 + .21, 1), (end - .17, -1)):
        if x > 20 and MOUTH[0] < y < MOUTH[1]:
            continue
        M = beam(b, (x, y, .02), (x, y, H - .48), .30, .34, STEEL, .028, X)
        for z in (.35, 2.9, 5.6):
            box(b, T3(x, y, z), (.28, .29, .014), STEEL)
        rounded(b, T3(x, y, .012), (.46, .44, .024), kit.SHADE, .006, 1)
        for a, c in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            kit.fastener(b, T3(x + a * .19, y + c * .18, .024), .016)
        block(kit.count("Collision_Frame"), T3(x, y, H / 2), (.36, .34, H))
        loft(b, [[Vector((x + s * .17, y + w, H - .485)), Vector((x + s * .17, y + w, H - 1.25)), Vector((x + s * .95, y + w, H - .485))] for w in (-.012, .012)], STEEL)
finish(b, "Frames")
b = bmesh.new()                                  # the lights hang between the frames in trays that somebody can reach from the crane
LIGHTS = [(x, y) for y in (21.85, 26.55, 31.25, 35.95) for x in (7.2, 12.0, 16.8)] + [(x, 39.7) for x in (7.2, 12.0, 16.8)] + [(x, 18.2) for x in (7.2, 12.0)]
for x, y in LIGHTS:
    if y < 22 and x > 16 and y < 21.4:
        continue
    rounded(b, T3(x, y, H - .115), (3.2, .52, .12), kit.SHADE, .018, 2)
    rounded(b, T3(x, y, H - .177), (3.04, .36, .010), kit.LIT, .003, 1)
    for s in (1, -1):
        for v in (1, -1):
            sweep(b, [Vector((x + s * 1.4, y + v * .18, H - .06)), Vector((x + s * 1.4, y + v * .18, H - .03))], .010, kit.SHADE, 6)
finish(b, "BayLights")

# ================================================================ the mouth, as one sees it from here: a deep frame, striped, with a light that says whether the air is held by a door or by a field
b = bmesh.new()
y0, y1, z0, z1 = MOUTH
ring = lambda g, x: [Vector((x, y, z)) for y, z in ((y0 - g, z0 - min(g, .46)), (y1 + g, z0 - min(g, .46)), (y1 + g, z1 + min(g, .24)), (y0 - g, z1 + min(g, .24)))]     # noqa: E731
loft(b, [ring(.42, X1 - .034), ring(.42, X1 - .16), ring(.40, X1 - .18), ring(.02, X1 - .18), ring(0, X1 - .16), ring(0, X1 + .02)], lambda i, k: STEEL if i != 2 else GUARD, cap=False)
for s, y in ((-1, y0 - .21), (1, y1 + .21)):
    for k in range(22):                          # stripes, sunk into the frame's face as enamel
        z = z0 + .10 + k * .34
        if z + .3 < z1:
            loft(b, [[Vector((x, y + .15 * u, z + v)) for u, v in ((-1, 0), (1, .14), (1, .30), (-1, .16))] for x in (X1 - .172, X1 - .1835)], GOLD)
for k in range(8):                               # the heavy hinge lines of the field's emitters
    y = y0 + 1 + 2 * k
    rounded(b, T3(X1 - .19, y, z0 - .20), (.055, .90, .17), kit.SHADE, .012, 2)
    rounded(b, T3(X1 - .222, y, z0 - .20), (.014, .78, .050), kit.FIELD, .004, 1)
finish(b, "MouthFrame")
STATE = {}
for s, y in ((-1, 21.72), (1, 39.15)):           # the state: a bar that stands upright when the doors are shut, and lies broken when only the field holds
    for tag, name, col in (("Shut", "Bay good", (.10, .85, .38)), ("Field", "Bay warning", (1, .16, .06))):
        K = STATE.get(tag)
        if K is None:
            K = STATE[tag] = kit.add(kit.material(name, tuple(v * .2 for v in col), 0, .4, 0))
            sh = bpy.data.materials[name].node_tree.nodes["Principled BSDF"]
            sh.inputs["Emission Color"].default_value = (*col, 1)
            sh.inputs["Emission Strength"].default_value = 5
        e = bmesh.new()
        for z, h in (((3.05, 1.30),) if tag == "Shut" else ((2.55, .30), (3.05, .30), (3.55, .30))):
            rounded(e, T3(X1 - .096, y - .14 * (1 if tag == "Field" else -1), z), (.030, .11, h), K, .010, 2)
        ob = finish(e, f"Mouth_{tag}_{1 if s < 0 else 2:02d}")
        ob["shows"] = "doors shut" if tag == "Shut" else "doors open, the field holds the air"
    e = bmesh.new()
    rounded(e, T3(X1 - .060, y, 3.05), (.055, .56, 1.60), kit.DARK, .016, 2)
    finish(e, f"MouthState_Case_{1 if s < 0 else 2:02d}")

# ================================================================ the gallery: one comes in above everything and sees at once what the ship carries
G0, G1, GX = 23.5, 41.0, 4.3
b = bmesh.new()
box(b, T3((X0 + GX) / 2 + .03, (G0 + G1) / 2, LEVEL - .035), (GX - X0 - .10, G1 - G0 - .08, .010), kit.DARK)
for j in range(9):                               # plates with a grip that boots have polished along the middle
    u0, u1 = G0 + (G1 - G0) * j / 9, G0 + (G1 - G0) * (j + 1) / 9
    rounded(b, T3((X0 + GX) / 2 + .03, (u0 + u1) / 2, LEVEL - .014), (GX - X0 - .08, u1 - u0 - .010, .028), STEEL, .005, 1)
for x in (X0 + .30, GX - .07):
    beam(b, (x, G0, LEVEL - .17), (x, G1 - .04, LEVEL - .17), .13, .24, STEEL, .016)
for y in np.arange(G0 + .1, G1, 1.74):
    beam(b, (X0 + .05, y, LEVEL - .15), (GX - .14, y, LEVEL - .15), .09, .18, STEEL, .012)
    if abs(y - 38) > 1:
        sweep(b, [Vector((X0 + .06, y, LEVEL - 1.15)), Vector((GX - .30, y, LEVEL - .28))], .034, STEEL, 12)          # braced to the wall: no post stands in anybody's way
rounded(b, T3(GX + .02, (G0 + G1) / 2, LEVEL - .13), (.024, G1 - G0 - .10, .30), GOLD, .005, 1)
finish(b, "Gallery")
block("Collision_Gallery", T3((X0 + GX) / 2, (G0 + G1) / 2, LEVEL - .14), (GX - X0, G1 - G0, .28))
HOIST = (4.42, 38.2, 6.92, 40.8)
b = bmesh.new()


def rail(path, gap=1.45, name="Rail"):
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
        if abs(p.z - q.z) < .01:
            d = (q - p).normalized()
            M = Matrix((d, Z.cross(d), Z)).transposed().to_4x4()
            M.translation = (p + q) / 2 + Z * .065
            rounded(b, M, (L, .010, .11), GOLD, .003, 1)
        block(kit.count(f"Collision_{name}"), _along(p, q, .55), (L, .06, 1.10))


def _along(p, q, up):
    d = (q - p).normalized()
    s = Z.cross(d).normalized()
    M = Matrix((d, s, d.cross(s))).transposed().to_4x4()
    M.translation = (p + q) / 2 + Z * up
    return M


x = GX - .06
rail([(x, HOIST[1] - .05, LEVEL), (x, G0 + .05, LEVEL), (3.15, G0 + .05, LEVEL)])
rail([(x, HOIST[3] + .05, LEVEL), (x, G1 - .06, LEVEL)], 1)
STEPS, RUN = 18, .285                            # the stairs run down towards the bow, along the wall
RISE = LEVEL / STEPS
for k in range(1, STEPS):
    y, z = G0 - RUN * (k - .5), LEVEL - RISE * k
    rounded(b, T3(2.42, y, z - .016), (1.26, .300, .032), STEEL, .006, 1)
    rounded(b, T3(2.42, y - .136, z - .0105), (1.24, .030, .0260), GOLD, .003, 1)
foot = G0 - RUN * (STEPS - 1) - .05
for x in (1.765, 3.075):
    p, q = Vector((x, G0 + .02, LEVEL - .16)), Vector((x, foot - .02, .16))
    rounded(b, _along(p, q, 0), ((q - p).length, .030, .30), STEEL, .006, 1)
rail([(3.11, G0 - .02, LEVEL - .06), (3.11, foot + .12, .12)], 1.1, "StairRail")
convex("Collision_Stairs", [Vector((x, y, z)) for x in (1.72, 3.10) for y, z in ((G0 + .01, LEVEL), (G0 + .01, LEVEL - .3), (foot, 0), (foot, .03), (G0 + .01, LEVEL - .01))])
finish(b, "GalleryRails")

# the loadmaster's place, where the gallery looks down on the craft
b = bmesh.new()
M = T3(GX - .42, 30.4, LEVEL) @ kit.RZ(-90)      # its user looks along +X: the local Y
rounded(b, M @ T3(0, .05, .48), (1.9, .34, .88), STEEL, .016, 2)
rounded(b, M @ T3(0, -.03, .945), (2.1, .56, .045), GUARD, .012, 2)
q = M @ T3(0, .02, .970) @ Matrix.Rotation(math.radians(14), 4, "X")
for s in (-1, 1):                                # two levers for the crane, one for the hoist; worn where hands hold them
    g = q @ T3(s * .22, -.07)
    rounded(b, g @ T3(0, 0, .006), (.13, .20, .012), kit.DARK, .004, 1)
    sweep(b, [g @ Vector((0, 0, .01)), g @ Vector((0, -.012 * s, .12))], .008, kit.SHADE, 10)
    kit.ball(b, g @ T3(0, -.012 * s, .135), (.021, .021, .024), kit.RED if s > 0 else kit.BRONZE, 14)
for k in range(4):
    kit.button(b, q @ T3(.50 + .09 * k, -.10, 0), .018, (kit.FIELD, kit.PEARL, kit.PEARL, kit.RED)[k])
m = M @ T3(-.66, .05, .972)                      # a small balance: it says by itself whether the ship is laden evenly
rounded(b, m @ T3(0, 0, .015), (.34, .20, .030), TIMBER, .008, 2)
revolve(b, [(0, .03), (.010, .03), (.007, .19), (0, .195)], kit.BRONZE, m, 14, closed=False)
T = m @ T3(0, 0, .18) @ Matrix.Rotation(math.radians(-5), 4, "Y")
sweep(b, [T @ Vector((-.13, 0, 0)), T @ Vector((.13, 0, 0))], .004, kit.BRONZE, 8)
for s in (1, -1):
    p = T @ Vector((s * .13, 0, 0))
    sweep(b, [p, p - Z * .075], .0012, kit.BRONZE, 4)
    revolve(b, [(0, 0), (.030, .002), (.036, .010), (.034, .010), (0, .004)], kit.BRONZE, Matrix.Translation(p - Z * .085), 20, closed=False)
    kit.ball(b, Matrix.Translation(p - Z * .070), (.012, .012, .012), (kit.SHADE, kit.DARK)[s > 0], 10)
home.cup(b, M @ T3(.18, -.17, .970) @ kit.RZ(40), kit.BLUE, False)
for k in range(3):                               # drawers and a knee space on the side of whoever works here
    if k != 1:
        for v in range(3):
            kit.plate(b, flat_at(M @ facing(((k - 1) * .63, -.1225, .20 + .255 * v), -Y) @ T3(-.29, -.12)), .58, .235, (kit.PALE, kit.BLUE, kit.PALE)[v], .010, .018)
rounded(b, M @ facing((0, -.1222, .50), -Y) @ T3(0, 0, .002), (.60, .76, .006), kit.DARK, .002, 1)
rounded(b, M @ T3(0, -.16, .10), (.58, .07, .025), kit.BRONZE, .008, 2)
for s in (-1, 0, 1):                             # towards the craft: plates, and a lamp in a cage
    kit.plate(b, flat_at(M @ facing((s * .62, .2222, .50), Y) @ T3(-.29, -.38)), .58, .76, (kit.PALE, kit.BLUE, kit.PALE)[s + 1], .008, .025, pull=False)
g = M @ T3(.93, .12, .967)
sweep(b, smooth([g @ Vector(p) for p in ((0, 0, 0), (0, 0, .42), (-.04, -.03, .52), (-.20, -.12, .52))], 5), .010, kit.BRONZE, 10)
revolve(b, [(.02, .06), (.045, .055), (.080, 0), (.077, 0), (.040, .045), (0, .048)], [kit.BLUE, kit.BLUE, kit.BLUE, kit.LIT, kit.LIT], Matrix.Translation(g @ Vector((-.22, -.13, .455))), 24, closed=False)
DESK_LAMP = g @ Vector((-.22, -.13, .445))
finish(b, "LoadmastersDesk")
block("Collision_LoadmastersDesk", M @ T3(0, .0, .49), (2.1, .58, .98))
empty("Stand_Loadmaster", M @ Vector((0, -.72, 0)), M.to_3x3() @ Y)
empty("Interact_Crane", M @ Vector((0, -.25, 1.05)), M.to_3x3() @ Y)
b = bmesh.new()                                  # on the wall behind: whose it is, and who is waiting
F = lambda y, z: facing((X0 + .034, y, z), X)     # noqa: E731
m = F(31.3, LEVEL + 1.62)
rounded(b, m @ T3(0, 0, .014), (1.84, 1.34, .028), kit.SHADE, .010, 2)
paper(b, m, 1.76, PLAN, .0305)
m = F(33.0, LEVEL + 1.62)
rounded(b, m @ T3(0, 0, .010), (.98, 1.38, .020), kit.SHADE, .010, 2)
paper(b, m, .92, TIDE, .0225)
paper(b, F(29.95, LEVEL + 1.55), .30, NOTE, .0035, -4)
paper(b, F(29.55, LEVEL + 1.42), .30, SHIFT, .0035, 5)
for y, z in ((29.95, 1.74), (29.55, 1.535)):
    revolve(b, [(.011, 0), (.011, .006), (.008, .009), (0, .009)], kit.RED, F(y, LEVEL + z) @ T3(0, 0, .0038), 16, closed=False)
q = facing((9.6, Y1 - .034, 5.95), -Y)           # the bay's name on the aft wall, large enough to read from the mouth
paper(b, q, 5.1, NUMBER, .0030)
finish(b, "Papers")

# ================================================================ below the gallery: suits, lashing gear, and a bench where things are mended
b = bmesh.new()
W = lambda y: T3(X0 + .034, y) @ kit.RZ(90)     # noqa: E731
for k in range(5):                               # lockers for the five who work outside
    F_ = T3(X0 + .34, 25.2 + .74 * k) @ kit.RZ(-90) @ kit.RZ(180)
    rounded(b, T3(X0 + .33, 25.2 + .74 * k, 1.06), (.58, .72, 2.06), STEEL, .012, 2)
    kit.plate(b, flat_at(facing((X0 + .621, 25.2 + .74 * k, 1.08), X) @ T3(-.33, -.96)), .66, 1.92, (kit.PALE, kit.PALE, kit.BLUE, kit.PALE, kit.PALE)[k], .010, .03)
    kit.vent(b, flat_at(facing((X0 + .632, 25.2 + .74 * k, 1.78), X) @ T3(-.16, -.07)), .32, .14, 5)
block("Collision_Lockers", T3(X0 + .33, 26.68, 1.06), (.60, 3.70, 2.1))
for k in range(9):                               # straps on pegs, each rolled the way its roller learned it. One peg is empty
    y, z = 29.5 + .36 * k, 1.52
    m = facing((X0 + .034, y, z), X)
    rounded(b, m @ T3(0, .12, .006), (.10, .10, .012), STEEL, .004, 1)
    sweep(b, smooth([m @ Vector(p) for p in ((0, .12, .01), (0, .12, .16), (0, .135, .19))], 3), .012, STEEL, 10)
    if k == 5:
        continue
    c = STRAP[(0, 0, 1, 0, 2, 0, 1, 2, 0)[k]]
    n, r0 = 15, .105 + .012 * (k % 3)
    for v in range(3):                           # a loop that hangs, three layers
        pts = smooth([Vector((math.sin(t) * (r0 - .012 * v), .12 - .30 - .012 * v + math.cos(t) * (.30 - .010 * v), .085 + .004 * v)) for t in np.linspace(0, math.tau, n)[:-1]], 2, closed=True)
        loft(b, [[m @ (Vector(p) + Z * u) for u in (-.024, .024)] + [m @ (Vector(p) * 1 + Vector((0, .004, 0)) + Z * u) for u in (.024, -.024)] for p in pts], c, ring=True)
    rounded(b, m @ T3(r0 - .01, -.14, .09), (.030, .10, .066), STEEL, .006, 1)
M = T3(X0 + .45, 35.1) @ kit.RZ(90)              # the bench: whoever works at it looks along +Y of this frame, at the wall
rounded(b, M @ T3(0, 0, .90), (2.5, .80, .07), TIMBER, .010, 2)
for s in (-1, 0, 1):
    rounded(b, M @ T3(s * 1.1, 0, .43), (.07, .68, .86), STEEL, .008, 1)
rounded(b, M @ T3(-.55, 0, .30), (1.0, .66, .030), STEEL, .006, 1)
for k in range(3):
    kit.plate(b, flat_at(M @ facing((.55, -.345, .25 + .22 * k), -Y) @ T3(-.47, -.10)), .94, .20, kit.BLUE, .010, .02)
rounded(b, M @ T3(.55, 0, .44), (1.0, .66, .70), STEEL, .008, 1)
m = M @ T3(-.82, -.22, .935)                     # a vise, a strap that is being sewn, a lamp
rounded(b, m @ T3(0, 0, .035), (.18, .20, .07), kit.DARK, .012, 2)
for v in (-.045, .045):
    rounded(b, m @ T3(0, v, .115), (.20, .045, .10), kit.DARK, .010, 2)
sweep(b, [m @ Vector((0, -.23, .09)), m @ Vector((0, -.05, .09))], .012, STEEL, 12)
sweep(b, [m @ Vector((-.10, -.225, .11)), m @ Vector((.10, -.225, .07))], .007, STEEL, 8)
pts = smooth([Vector(p) for p in ((-.45, -.12, .939), (-.20, -.16, .939), (.0, -.06, .945), (.22, -.14, .939), (.50, -.30, .940), (.60, -.405, .925), (.615, -.42, .70), (.62, -.43, .30))], 5)
loft(b, [[M @ (Vector(p) + Vector((0, v, 0))) for v in (-.024, .024)] + [M @ (Vector(p) + Vector((0, v, .003))) for v in (.024, -.024)] for p in pts], STRAP[0])
m = M @ T3(.95, .22, .935)
sweep(b, smooth([m @ Vector(p) for p in ((0, 0, 0), (0, 0, .30), (-.10, -.05, .46), (-.26, -.14, .46))], 5), .009, kit.BRONZE, 10)
revolve(b, [(.02, .06), (.045, .055), (.075, 0), (.072, 0), (.040, .045), (0, .048)], [kit.BLUE, kit.BLUE, kit.BLUE, kit.LIT, kit.LIT], Matrix.Translation(m @ Vector((-.27, -.145, .40))), 24, closed=False)
BENCH_LAMP = m @ Vector((-.27, -.145, .39))
r_ = facing((X0 + .034, 35.1, 1.62), X)          # its tools, each with its outline
rounded(b, r_ @ T3(0, 0, .010), (2.3, .90, .020), GUARD, .006, 1)
for k in range(11):
    u, l = -1.0 + .20 * k, (.34, .30, .26, .22, .18, .40, .24, .30, .20, .36, .28)[k]
    sweep(b, smooth([r_ @ Vector(p) for p in ((u, .34, .02), (u, .34, .05), (u, .36, .065))], 3), .005, kit.BRONZE, 6)
    if k == 7:
        continue
    sweep(b, [r_ @ Vector((u, .32, .045)), r_ @ Vector((u, .32 - l * .55, .045))], .008, STEEL, 8)
    rounded(b, r_ @ T3(u, .32 - l * .78, .045), (.030, l * .46, .030), (kit.RED, TIMBER, kit.BLUE)[k % 3], .008, 2)
    if k % 4 == 1:
        rounded(b, r_ @ T3(u, .33, .045), (.12, .045, .040), STEEL, .008, 2)
finish(b, "BelowTheGallery")
block("Collision_Bench", M @ T3(0, 0, .47), (2.5, .80, .94))
empty("Stand_Bench", M @ Vector((0, -.95, 0)), M.to_3x3() @ Y)
b = bmesh.new()                                  # a line of light under the gallery, and the emergency gear
for y in (25.6, 29.6, 35.1):
    rounded(b, T3(3.2, y, LEVEL - .315), (.20, 2.5, .050), kit.SHADE, .010, 2)
    rounded(b, T3(3.2, y, LEVEL - .3425), (.13, 2.36, .008), kit.LIT, .002, 1)
finish(b, "GalleryLights")
b = bmesh.new()
WALL = lambda x, y, a: T3(x, y) @ kit.RZ(a)     # a wall frame: -Y into the room
kit.stores(b, WALL(X0 + .034, 37.0, 90), "Collision_Stores_1", None, False)
kit.stores(b, WALL(X1 - 1.9, Y1 - .034, 0), "Collision_Stores_2", None, True)
kit.stores(b, WALL(X0 + .034, 39.8, 90) @ T3(0, 0, LEVEL), "Collision_Stores_3", None, False)
ready = [(X0 + .034, y, 90, z) for y, z in ((24.6, 2.45), (37.0, 2.45), (28.3, LEVEL + 2.35), (35.0, LEVEL + 2.35), (38.0, LEVEL + 2.62))] + [(x, Y1 - .034, 0, 2.9) for x in (8.4, 14.0, 18.6)] + [(x, Y0 + .034, 180, 2.9) for x in (4.2, 10.0, 14.6)]
for x, y, a, z in ready:
    kit.battery(b, WALL(x, y, a) @ facing((0, 0, z), -Y), .60, .065)
home.intercom(b, WALL(X0 + .034, 36.75, 90) @ facing((0, 0, LEVEL + 1.45), -Y))
home.intercom(b, WALL(X0 + .034, 24.25, 90) @ facing((0, 0, 1.45), -Y))
finish(b, "Fittings")

b = bmesh.new()                                  # what the ship needs runs openly through this room: pipes, a tray of cables, valves that one can reach
AFT, FORE = Y1 - .034, Y0 + .034
for k, (z, r_, m) in enumerate(((5.38, .055, STEEL), (5.24, .035, kit.BRONZE), (5.13, .035, kit.BLUE))):
    for y, s, xs in ((AFT, -1, (7.4, 20.9)), (FORE, 1, (3.4, 15.2))):
        sweep(b, [Vector((xs[0], y + s * .10, z)), Vector((xs[1], y + s * .10, z))], r_, m, 14)
for y, s, xs in ((AFT, -1, (7.4, 20.9)), (FORE, 1, (3.4, 15.2))):
    for x in np.arange(xs[0] + .25, xs[1], 1.9):
        rounded(b, T3(x, y + s * .012, 5.25), (.07, .024, .46), kit.SHADE, .006, 1)
        for z in (5.455, 5.29, 5.18, 5.075):
            rounded(b, T3(x, y + s * .085, z), (.05, .17, .014), kit.SHADE, .004, 1)
for x, y, s, z in ((14.9, AFT, -1, 5.24), (16.1, AFT, -1, 5.13), (4.1, FORE, 1, 5.13)):           # where a pipe comes down to a valve
    m = kit.BRONZE if z > 5.2 else kit.BLUE
    sweep(b, smooth([Vector((x, y + s * .10, z)), Vector((x, y + s * .10, z - .12)), Vector((x, y + s * .10, 2.4)), Vector((x, y + s * .10, 1.55))], 3), .035, m, 12)
    revolve(b, [(0, -.07), (.055, -.06), (.065, 0), (.055, .06), (0, .07)], STEEL, T3(x, y + s * .10, 1.50), 20, closed=False)
    q = T3(x, y + s * .165, 1.50) @ Matrix.Rotation(math.radians(90), 4, "X")
    revolve(b, [(.085, -.010), (.095, 0), (.085, .010), (.075, 0)], kit.RED, q, 28)
    for t in range(3):
        sweep(b, [q @ Vector((.082 * math.cos(2.1 * t), .082 * math.sin(2.1 * t), 0)), q.translation], .008, kit.RED, 6)
    revolve(b, [(0, -.16), (.05, -.16), (.05, -.13), (.034, -.12), (.034, -.05)], kit.BRONZE, T3(x, y + s * .10, 1.50), 20, closed=False)
M = T3(16.1, AFT, .80)                           # the hose that fills the craft's tanks, coiled on its drum
for k in range(5):
    R_ = .36 - .004 * k
    sweep(b, [M @ Vector((R_ * math.cos(t), -.06 - .036 * k, R_ * math.sin(t))) for t in np.linspace(0, math.tau, 29)], .016, RUBBER, 8)
revolve(b, [(0, 0), (.32, 0), (.32, .22), (.40, .22), (.40, .235), (.10, .235), (.08, .26), (0, .26)], STEEL, M @ Matrix.Rotation(math.radians(90), 4, "X"), 32, closed=False)
finish(b, "Pipes")
b = bmesh.new()                                  # over the gallery a line of light of its own, so that nobody misses a step
for y in (26.2, 30.6, 35.9):
    rounded(b, T3(X0 + .30, y, LEVEL + 2.86), (.18, 2.6, .07), kit.SHADE, .012, 2)
    rounded(b, T3(X0 + .30, y, LEVEL + 2.820), (.12, 2.46, .010), kit.LIT, .003, 1)
    for s in (-1, 1):
        rounded(b, T3(X0 + .13, y + s * .9, LEVEL + 2.87), (.20, .04, .04), kit.SHADE, .006, 1)
finish(b, "GalleryTopLights")
# ================================================================ rings in the floor, and the tether rail before the mouth
def well(bm):
    revolve(bm, [(.085, .0015), (.083, .0045), (.068, .0045), (.066, .003), (.060, .0030), (0, .0030)], [STEEL] * 3 + [kit.DARK] * 2, Matrix(), 20, closed=False)
    sweep(bm, [Vector((.045 * math.cos(t), .045 * math.sin(t) - .004, .010)) for t in np.linspace(.35, 5.93, 14)], .0055, STEEL, 6)


# in the floor of each field, where its lashings end
RINGS = [(x, y) for n, xs in {1: (6.05, 6.75, 7.90), 2: (9.15, 9.97, 10.80), 4: (8.76, 9.45, 10.14), 5: (11.50, 12.15, 13.25), 6: (15.20, 15.90, 16.60, 17.30)}.items() for x in xs for y in (FIELDS[n][1] + .22, FIELDS[n][3] - .22)] + \
    [(x, y) for x in (11.80, 14.10) for y in (18.25, 19.35)] + [(x, y) for x in (8.2, 17.0) for y in (24.8, 27.6, 33.2, 36.0)]
for k, (x, y) in enumerate(RINGS):
    kit.place(f"FloorRing_{k + 1:02d}", kit.again("FloorRing", well), T3(x, y) @ kit.RZ(37 * k))
b = bmesh.new()
for y in (21.5, 39.3):                           # the line that people clip on to when the doors open: a cable at shoulder height on each side
    a, c = Vector((X1 - .4, y - (.15 if y < 30 else -.15), 1.35)), Vector((17.7, y + (1.5 if y < 30 else 1.35), 1.35))
    if y > 30:
        c = Vector((16.0, Y1 - .10, 1.35))
        a = Vector((X1 - .25, Y1 - .10, 1.35))
        sweep(b, [a, c], .006, STEEL, 6)
        for p in (a, c, a.lerp(c, .5)):
            rounded(b, Matrix.Translation(p + Y * .035), (.07, .09, .07), GOLD, .010, 2)
        for k, u in enumerate((.22, .34, .68)):  # tethers wait on it
            p = a.lerp(c, u)
            pts = smooth([p, p + Vector((.01, -.03, -.10)), p + Vector((.07, -.05, -.62)), p + Vector((-.05, -.05, -.95 - .1 * k)), p + Vector((-.10, -.045, -.55))], 5)
            sweep(b, pts, .008, STRAP[(0, 2, 0)[k]], 8)
            rounded(b, Matrix.Translation(p - Z * .03), (.025, .05, .09), GOLD, .008, 2)
finish(b, "TetherLine")
b = bmesh.new()                                  # a hoop on the aft wall, at the height that it has always had
q = facing((18.0, Y1 - .034, 3.35), -Y)
rounded(b, q @ T3(0, 0, .020), (1.30, .85, .022), kit.PEARL, .006, 1)
kit.framed(b, flat_at(q @ T3(-.25, -.24, .0312)), .50, .38, r=.01, rim=.03, high=.003, bend=1, mat=kit.RED, fill=kit.PEARL)
revolve(b, [(.233, 0), (.225, .008), (.217, 0), (.225, -.008)], kit.RED, Matrix.Translation((18.0, Y1 - .034 - .42, 3.05)), 36)
rounded(b, T3(18.0, Y1 - .034 - .115, 3.05), (.14, .17, .05), kit.RED, .008, 1)
for k in range(12):                              # a net that somebody knots again each time
    for s in (1, -1):
        sweep(b, smooth([Vector((18 + r * math.cos(t), Y1 - .454 + r * math.sin(t), z)) for r, t, z in ((.222, math.tau * k / 12, 3.043), (.165, math.tau * (k + s * .5) / 12, 2.90), (.130, math.tau * (k + s * 1.0) / 12, 2.76), (.118, math.tau * (k + s * 1.5) / 12, 2.64))], 2), .0035, LINEN, 5)
finish(b, "Hoop")

# ================================================================ the crane: two rails under the roof, a bridge between them, a trolley on the bridge, and a hook
RZ_, RX = 7.60, (5.0, 14.9)
b = bmesh.new()
for x in RX:
    beam(b, (x, 17.35, RZ_), (x, Y1 - .25, RZ_), .18, .30, GOLD, .022)
    for y in FRAMES:
        rounded(b, T3(x, y, 7.835), (.22, .30, .164), STEEL, .008, 1)
    for y in (17.33, Y1 - .23):
        rounded(b, T3(x, y, RZ_ + .03), (.20, .06, .34), kit.DARK, .010, 1)
finish(b, "CraneRails")
bridge = pivot("Crane_Bridge", (0, 24.9, 0))
b = bmesh.new()
for y in (-.34, .34):
    beam(b, (RX[0] - .32, y, RZ_ - .40), (RX[1] + .32, y, RZ_ - .40), .15, .34, GOLD, .020)
for x in RX:
    rounded(b, T3(x, 0, RZ_ - .215), (.16, 1.5, .100), STEEL, .012, 2)
    for y in (-.6, .6):
        for s in (1, -1):                        # shoes that hold the lower flange
            rounded(b, T3(x + s * .128, y, RZ_ - .155), (.050, .16, .20), STEEL, .012, 2)
for k in range(12):                              # black and yellow at both ends
    for x in (RX[0] - .30 + .10 * k, RX[1] + .28 - .10 * k):
        if k % 2 == 0 and k < 8:
            for y in (-.34, .34):
                box(b, T3(x, y + math.copysign(.0095, y), RZ_ - .40), (.05, .0030, .28), kit.DARK)
rounded(b, T3(RX[0] + 1.1, .53, RZ_ - .40), (.9, .22, .26), kit.SHADE, .020, 2)
rounded(b, T3(RX[0] + 1.1, .645, RZ_ - .40), (.30, .012, .07), kit.FIELD, .003, 1)
finish(b, "Crane_Bridge_Mesh", bridge)
trolley = pivot("Crane_Trolley", (8.6, 0, RZ_ - .225), bridge)
b = bmesh.new()
rounded(b, T3(0, 0, .030), (.95, .96, .050), STEEL, .010, 2)
revolve(b, [(0, -.30), (.13, -.30), (.15, -.28), (.15, -.25), (.115, -.24), (.115, .24), (.15, .25), (.15, .28), (.13, .30), (0, .30)], kit.SHADE, T3(0, 0, .215) @ Matrix.Rotation(math.radians(90), 4, "X"), 28, closed=False)
for s in (1, -1):
    rounded(b, T3(0, s * .36, .16), (.30, .05, .24), GOLD, .012, 2)
rounded(b, T3(.33, 0, .17), (.22, .40, .22), GOLD, .020, 2)
finish(b, "Crane_Trolley_Mesh", trolley)
DROP = 2.1
cable = pivot("Crane_Cable", (0, 0, .10), trolley)
b = bmesh.new()
for s in (1, -1):
    for v in (1, -1):
        sweep(b, [Vector((s * .05, v * .11, 0)), Vector((s * .05, v * .11, -1))], .007, kit.SHADE, 6)
finish(b, "Crane_Cable_Mesh", cable)
cable.scale = (1, 1, DROP)
hook = pivot("Crane_Hook", (0, 0, .10 - DROP), trolley)
b = bmesh.new()
rounded(b, T3(0, 0, -.06), (.20, .34, .30), GOLD, .030, 3)
for s in (1, -1):
    revolve(b, [(0, 0), (.055, 0), (.055, .008), (0, .010)], STEEL, T3(.1005, s * .08, -.03) @ Matrix.Rotation(math.radians(90), 4, "Y"), 18, closed=False)
sweep(b, smooth([Vector(p) for p in ((0, 0, -.20), (0, 0, -.30), (0, .045, -.37), (0, .065, -.45), (0, 0, -.53), (0, -.08, -.48), (0, -.095, -.41))], 6), .026, STEEL, 14)
sweep(b, [Vector((0, .030, -.345)), Vector((0, -.085, -.415))], .007, kit.BRONZE, 8)
revolve(b, [(0, -.045), (.045, -.045), (.050, -.03), (.050, .0), (.03, .012), (0, .012)], STEEL, T3(0, 0, -.215), 18, closed=False)
finish(b, "Crane_Hook_Mesh", hook)
empty("Crane_Hook_Load", (0, 0, -.49), parent=hook)
block("Collision_Crane_Hook", T3(0, 0, -.25), (.24, .36, .62), hook)
clip("Crane_Travel", bridge, "location", [(1, (0, 24.9, 0)), (140, (0, 18.2, 0))])
clip("Crane_Cross", trolley, "location", [(1, (8.6, 0, RZ_ - .225)), (110, (13.9, 0, RZ_ - .225))])
LOW = 5.55
clip("Crane_Lower", cable, "scale", [(1, (1, 1, DROP)), (120, (1, 1, LOW))], True)
clip("Crane_Lower", hook, "location", [(1, (0, 0, .10 - DROP)), (120, (0, 0, .10 - LOW))], True)

# ================================================================ the hoist, for what is too heavy for the stairs
x0, y0, x1, y1 = HOIST
b = bmesh.new()
for y in (y0 + .09, y1 - .09):                   # two masts at the gallery's edge
    beam(b, (x1 + .10, y, .022), (x1 + .10, y, 4.9), .16, .18, GOLD, .016, X)
    rounded(b, T3(x1 + .10, y, .0165), (.34, .32, .027), STEEL, .008, 1)
beam(b, (x1 + .10, y0 + .02, 4.95), (x1 + .10, y1 - .02, 4.95), .16, .16, GOLD, .016)
paper(b, facing((x1 + .195, (y0 + y1) / 2, 4.95), X) @ T3(0, -.42), 1.05, NOSE, .004)
rounded(b, facing((x1 + .195, (y0 + y1) / 2, 4.95), X) @ T3(0, -.42, -.014), (1.12, .65, .030), kit.SHADE, .008, 1)
finish(b, "Hoist_Masts")
for k, y in enumerate((y0 + .09, y1 - .09)):
    block(f"Collision_Hoist_Mast_{k + 1}", T3(x1 + .10, y, 2.5), (.20, .20, 5.0))
lift = pivot("Hoist_Platform", ((x0 + x1) / 2, (y0 + y1) / 2, .09))
w, d = x1 - x0 - .06, y1 - y0 - .06
b = bmesh.new()
rounded(b, T3(0, 0, -.035), (w, d, .070), STEEL, .010, 1)
loft(b, [[Vector((x, y, z)) for x, y in ((-w / 2 + .02, -d / 2 + .0), (w / 2 - .02, -d / 2 + .0))] + [Vector((x, y, z2)) for x, y, z2 in ((w / 2 - .02, -d / 2 - .34, z - .068), (-w / 2 + .02, -d / 2 - .34, z - .068))] for z in (-.004, -.018)], GOLD)
for s in (1, -1):
    rounded(b, T3(w / 2 + .06, s * (d / 2 - .06), .30), (.16, .12, .74), STEEL, .014, 2)
    sweep(b, smooth([Vector((-.9, s * (d / 2 - .05), 0)), Vector((-.9, s * (d / 2 - .05), 1.0)), Vector((-.8, s * (d / 2 - .05), 1.06)), Vector((w / 2 - .1, s * (d / 2 - .05), 1.06)), Vector((w / 2 - .02, s * (d / 2 - .05), 1.0)), Vector((w / 2 - .02, s * (d / 2 - .05), 0))], 4), .021, kit.BRONZE, 10) if s > 0 else None
m = T3(w / 2 - .12, d / 2 - .22, 0)
rounded(b, m @ T3(0, 0, .55), (.10, .14, 1.10), kit.SHADE, .014, 2)
kit.button(b, m @ facing((-.052, 0, 1.00), -X), .024, kit.FIELD)
kit.button(b, m @ facing((-.052, 0, .92), -X), .024, kit.PEARL)
finish(b, "Hoist_Platform_Mesh", lift)
block("Collision_Hoist_Platform", T3(0, 0, -.04), (w, d, .08), lift)
empty("Interact_Hoist", (w / 2 - .5, d / 2 - .22, 1.0), X, lift)
clip("Hoist_Raise", lift, "location", [(1, tuple(lift.location)), (150, (lift.location.x, lift.location.y, LEVEL))])
gate = pivot("Hoist_Gate", (GX - .06, y0 + .06, LEVEL))        # a chain across the gallery's edge
b = bmesh.new()
for z in (.98, .52):
    for k in range(50):
        t = (k + .5) / 50
        p = Vector((0, (y1 - y0 - .12) * t, z - .34 * t * (1 - t)))
        M = Matrix.Translation(p) @ Matrix.Rotation(math.atan(-.34 * (1 - 2 * t) / (y1 - y0)), 4, "X") @ Matrix.Rotation(math.radians(90) * (k % 2), 4, "Y")
        sweep(b, [M @ Vector((.011 * math.cos(a), .034 * math.sin(a), 0)) for a in np.linspace(0, math.tau, 9)], .0042, GOLD if k // 5 % 2 else STEEL, 5)
finish(b, "Hoist_Gate_Mesh", gate)
block("Collision_Hoist_Gate", T3(0, (y1 - y0) / 2 - .06, .55), (.06, y1 - y0 - .12, 1.1), gate)

# ================================================================ what the ship carries. Each field is one owner's, and the lashings are this crew's
TAGS = "trade/tags/pictures/"


def crate(name, file, x, y, turn=0, z=0, tag=None, parent=None):
    """A crate of trade/containers, which tools/plant_in.py sets in. turn: 0 looks along -Y. tag: (whose tag, owner, contents, handling)."""
    e = empty(name, (x, y, z), (math.sin(math.radians(turn)), -math.cos(math.radians(turn)), 0), parent)
    e["model"] = file if "/" in file else f"trade/containers/{file}.glb"
    if tag:
        who, owner, what, care = tag
        at_ = MARKS[file]
        t = empty(name + "_Tag", at_, (0, -1, 0), e)
        t["model"] = f"trade/tags/{who}_tag.glb"
        pics_ = {"Field_Contents": TAGS + f"contents/{what}.png"}
        if owner:
            pics_["Field_Owner"] = TAGS + f"owner/{owner}.png"
        if care:
            pics_["Field_Handling"] = TAGS + f"handling/{care}.png"
        t["pictures"] = pics_
    return e


def marks():
    """Where each container's own Tag_01 lies, read from its file."""
    import json
    import struct
    out = {}
    folder = os.path.join(HERE, "..", "trade", "containers")
    for f in os.listdir(folder):
        if f.endswith(".glb") and "_LOD" not in f:
            with open(os.path.join(folder, f), "rb") as g:
                h = g.read(20)
                j = json.loads(g.read(struct.unpack("<I", h[12:16])[0]))
            for n in j["nodes"]:
                if n["name"] == "Tag_01":
                    x, y, z = n.get("translation", (0, 0, 0))
                    out[f[:-4]] = (x, -z, y)
    return out


MARKS = marks()
b = bmesh.new()


def strap(a, c, top, over, col=0, w=.050, ratchet=.35):
    """A lashing from a ring at a to a ring at c, over a load. over: the two upper edges that it bends around, as points; top isn't needed then."""
    pts = [Vector(a), *(Vector(p) for p in over), Vector(c)]
    run = (pts[-1] - pts[0]).normalized()
    side = Vector((-run.y, run.x, 0)).normalized()
    path = [pts[0]]
    for i in range(1, len(pts) - 1):             # round each edge in three small steps
        u, v = (pts[i - 1] - pts[i]).normalized(), (pts[i + 1] - pts[i]).normalized()
        path += [pts[i] + u * .018, pts[i] + (u + v) * .005, pts[i] + v * .018]
    path.append(pts[-1])
    loops = []
    for i, p in enumerate(path):
        d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        n = side.cross(d).normalized()
        n = n if n.z > 0 or abs(n.z) < 1e-3 and n.dot(p - (pts[0] + pts[-1]) / 2) > 0 or n.dot(p - Vector(((pts[0] + pts[-1]) / 2).to_tuple())) > 0 else -n
        loops.append([p + side * (s * w / 2) + n * l for s, l in ((-1, .0015), (1, .0015), (1, .0045), (-1, .0045))])
    loft(b, loops, STRAP[col])
    q, r = pts[0], pts[1]                        # a ratchet where a hand reaches it, and a hook in the ring
    d = (r - q).normalized()
    n = side.cross(d).normalized()
    n = n if n.dot(q - (pts[0] + pts[-1]) / 2) > 0 else -n
    M = Matrix((side * (1 if side.cross(d).dot(n) > 0 else -1), d, n)).transposed().to_4x4()
    M.translation = q + d * (r - q).length * ratchet
    rounded(b, M @ T3(0, 0, .016), (.075, .15, .022), STEEL, .006, 1)
    rounded(b, M @ T3(0, .02, .036), (.058, .17, .012), (kit.RED, kit.BLUE, kit.SHADE)[col], .005, 1)
    sweep(b, [M @ Vector((-.045, -.05, .018)), M @ Vector((.045, -.05, .018))], .009, STEEL, 8)
    for p, e in ((pts[0], pts[1]), (pts[-1], pts[-2])):
        u = (e - p).normalized()
        sweep(b, [p + u * .10, p + u * .03, p + Z * .004], .007, STEEL, 8)


def over(box_, along, at, col, ring0=None, ring1=None, via=()):
    """A lashing across a box (x0, y0, x1, y1, height), along x or y, at a place on the other axis. via: edges that it bends around on its way down."""
    x0, y0, x1, y1, h = box_
    if along == "y":
        strap((at, y0 - .30 if ring0 is None else ring0, .012), (at, y1 + .30 if ring1 is None else ring1, .012), 0, [(at, y0 - .004, h + .004), (at, y1 + .004, h + .004), *via], col)
    else:
        strap((x0 - .30 if ring0 is None else ring0, at, .012), (x1 + .30 if ring1 is None else ring1, at, .012), 0, [(x0 - .004, at, h + .004), (x1 + .004, at, h + .004)], col)


human = lambda what, care=None: ("human", "human", what, care)     # noqa: E731
# 1: what the ship itself lives on. The crates are as tidy as the person who packed them
crate("Load_Ship_01", "human_crate_xl", 6.60, 18.75, 180, 0, human("group_food"))
crate("Load_Ship_02", "human_crate_l", 6.05, 18.35, 180, 1.8, human("water_filter"))
crate("Load_Ship_03", "human_crate_m", 7.25, 18.55, 172, 1.8, human("medical_kit"))
over((5.4, 17.95, 7.8, 19.55, 1.8), "y", 6.75, 1, 17.82, 20.28)
over((5.45, 17.95, 6.65, 18.75, 2.7), "y", 6.05, 1, 17.82, 20.28, [(6.05, 19.554, 1.804)])
# 2: for a town that plants in nine days
crate("Load_Town_01", "marowen_crate_l", 9.15, 18.35, 180, 0, ("marowen", "marowen", "seed_stock", "dry"))
crate("Load_Town_02", "marowen_crate_l", 10.38, 18.35, 180, 0, ("marowen", "marowen", "seed_stock", "dry"))
crate("Load_Town_03", "marowen_crate_l", 9.15, 18.35, 180, .9, ("marowen", "marowen", "mended_cloth", None))
crate("Load_Town_04", "marowen_crate_m", 10.30, 18.37, 176, .9, ("marowen", "marowen", "reference_clock", "fragile"))
over((8.55, 17.95, 10.98, 18.75, 1.8), "y", 9.15, 2, 17.82, 20.28)
over((8.55, 17.95, 10.98, 18.75, .9), "y", 10.80, 2, 17.82, 20.28)
# 3: first off. It stands nearest to the way out of the field, and nothing stands on it
crate("Load_Clinic_01", "crate_cold", 12.35, 19.35, 180, 0, ("hallin", "hallin", "fever_medicine", "cold"))
crate("Load_Clinic_02", "crate_cold", 13.25, 19.35, 180, 0, ("hallin", "hallin", "fever_medicine", "cold"))
crate("Load_Clinic_03", "hallin_crate_l", 12.85, 18.25, 180, 0, ("hallin", "hallin", "heat_pack", None))
over((11.95, 19.05, 13.65, 19.65, .6), "x", 19.35, 0, 11.80, 14.10)
over((12.25, 17.85, 13.45, 18.65, .9), "x", 18.25, 0, 11.80, 14.10)
# 4: titanium, as it came out of the rock, in an open frame
rounded(b, T3(9.45, 39.55, .10), (2.2, 1.5, .050), TIMBER, .008, 1)
for y in (-.60, 0, .60):
    rounded(b, T3(9.45, 39.55 + y, .0375), (2.2, .12, .075), TIMBER, .008, 1)
for k, (x, y, a, s) in enumerate(((8.95, 39.5, 20, 1), (9.95, 39.6, 200, 1))):
    e = empty(f"Load_Yard_{k + 1:02d}", (x, y, .125), (math.sin(math.radians(a)), -math.cos(math.radians(a)), 0))
    e["model"] = "mining/materials/titanium.glb"
for x in (8.76, 10.14):
    over((8.4, 39.34, 10.5, 39.76, .545), "y", x, 1, 38.42, 40.38)
# 5: for a wedding. Somebody tied a ribbon to it
crate("Load_Wedding_01", "amarit_crate_l", 12.0, 39.75, 0, 0, ("amarit", "amarit", "glassware", "fragile"))
crate("Load_Wedding_02", "amarit_crate_l", 13.22, 39.75, 0, 0, ("amarit", "amarit", "tea", "dry"))
crate("Load_Wedding_03", "amarit_crate_m", 12.15, 39.75, 4, .9, ("amarit", "amarit", "spirits", "upright"))
over((11.4, 39.35, 13.82, 40.15, .9), "y", 13.25, 0, 38.42, 40.38)
over((11.75, 39.45, 12.55, 40.05, 1.5), "y", 12.15, 0, 38.42, 40.38)
q = Vector((12.0, 39.337, .62))
for s in (1, -1):
    pts = smooth([q + Vector(p) for p in ((0, 0, 0), (s * .06, -.020, .050), (s * .13, -.022, .035), (s * .09, -.016, -.020), (0, -.004, 0))], 5)
    loft(b, [[Vector(p) + Z * u for u in (-.014, .014)] + [Vector(p) + Vector((0, .0015, u)) for u in (.014, -.014)] for p in pts], STRAP[2])
    pts = smooth([q + Vector(p) for p in ((0, -.005, 0), (s * .03, -.016, -.07), (s * .045, -.010, -.15), (s * .035, -.016, -.23))], 4)
    loft(b, [[Vector(p) + X * u for u in (-.013, .013)] + [Vector(p) + Vector((u, .0015, 0)) for u in (.013, -.013)] for p in pts], STRAP[2])
kit.ball(b, Matrix.Translation(q + Vector((0, -.012, 0))), (.016, .012, .016), STRAP[2], 10)
crate("Load_Bow_01", "tank_liquid", 16.9, 24.1, 45, 0, human("group_fuel"))       # for the craft: what it drinks stands beside it
crate("Load_Bow_02", "tank_gas", 17.9, 25.0, 45, 0, human("group_ship_parts"))
for name, (x, y, a, c) in {"1": (6.6, 18.75, 2.4, 1.6), "1b": (6.05, 18.35, 1.2, .8), "2": (9.77, 18.35, 2.42, .8), "3": (12.8, 19.35, 1.7, .6), "3b": (12.85, 18.25, 1.2, .8), "4": (9.45, 39.55, 2.2, 1.5), "5": (12.61, 39.75, 2.42, .8)}.items():
    h = {"1": 1.8, "1b": 2.7, "2": 1.8, "3": .6, "3b": .9, "4": .9, "5": 1.5}[name]
    block("Collision_Lashed_" + name, T3(x, y, h / 2), (a, c, h))
finish(b, "Lashings")
b = bmesh.new()
for x, y, n in ((16.25, 21.4, 0),):              # 6: kept free. Only two straps lie in it, laid out as if for something broad
    for s in (-.55, .55):
        pts = smooth([Vector((x + s, 20.45, .008)), Vector((x + s + .03, 21.0, .004)), Vector((x + s - .02, 21.6, .004)), Vector((x + s + .01, 22.35, .008))], 5)
        loft(b, [[Vector(p) + X * u for u in (-.025, .025)] + [Vector(p) + Vector((u, 0, .003)) for u in (.025, -.025)] for p in pts], STRAP[0])
finish(b, "Field_06_Straps")

# two things that belong to stories. They rest hidden
nobodys = pivot("Load_Nobodys", (7.6, 22.5, 0))
nobodys["shown"] = False
b = bmesh.new()
for s, t, w_, d_ in ((0, -.85, 2.0, .05), (0, .85, 2.0, .05), (-.975, 0, .05, 1.65), (.975, 0, .05, 1.65)):        # tape on the floor, put down in a hurry
    rounded(b, T3(s, t, .0035), (w_, d_, .0020), STRAP[2], .0006, 1)
C = T3(.15, -1.35, 0) @ kit.RZ(172)              # a folding chair, its back to nobody
for s in (1, -1):
    sweep(b, [C @ Vector((s * .20, -.24, .012)), C @ Vector((s * .20, .24, .80))], .012, STEEL, 8)
    sweep(b, [C @ Vector((s * .175, .24, .012)), C @ Vector((s * .175, -.20, .44))], .012, STEEL, 8)
rounded(b, C @ T3(0, 0, .450), (.40, .38, .022), TIMBER, .008, 1)
rounded(b, C @ T3(0, .232, .74) @ Matrix.Rotation(math.radians(-31), 4, "X"), (.40, .018, .16), TIMBER, .006, 1)
home.cup(b, T3(.62, -1.20, .0) @ kit.RZ(50), kit.PEARL, False)
kit.cloth(b, [[C @ Vector((-.17 + .34 * u, .285 + .018 * math.sin(5 * u) * v, .80 - .42 * v)) for v in np.linspace(0, 1, 8)] for u in np.linspace(0, 1, 9)], .006, WOOL)
finish(b, "Load_Nobodys_Things", nobodys)
crate("Load_Nobodys_Crate", "crate_live", 0, 0, 0, 0, ("plain", None, "group_living", "alive"), nobodys)
block("Collision_Load_Nobodys", T3(0, 0, .45), (1.2, .8, .9), nobodys)
empty("Interact_Load_Nobodys", (0, -.75, .6), Y, nobodys)
seal = pivot("Load_Broken_Seal", (16.25, 21.4, 0))
seal["shown"] = False
seal["field"] = 6
b = bmesh.new()
crate("Load_Broken_Seal_Crate", "stelk_crate_l", 0, 0, 180, 0, ("stelk", "stelk", "group_documents", None), seal)
x0, y0, x1, y1 = -.6, -.4, .6, .4
for s in (-.35, .35):
    strap((s, -.98, .012), (s, .98, .012), 0, [(s, y0 - .004, .904), (s, y1 + .004, .904)], 0)
revolve(b, [(0, .0), (.019, .0), (.021, .003), (.017, .007), (0, .008)], kit.GREY, T3(.18, .78, .0), 16, closed=False)           # half a lead seal on the floor
sweep(b, smooth([Vector(p) for p in ((.18, .78, .006), (.21, .81, .010), (.20, .86, .006), (.25, .88, .004))], 4), .0011, STEEL, 5)
finish(b, "Load_Broken_Seal_Things", seal)
block("Collision_Load_Broken_Seal", T3(0, 0, .45), (1.2, .8, .9), seal)
empty("Interact_Load_Broken_Seal", (0, .75, .7), -Y, seal)

# ================================================================ the work that is never quite finished
b = bmesh.new()
M = T3(15.1, 24.3, 0) @ kit.RZ(28)               # a cart that somebody left out, with a strap and a pair of gloves on it
rounded(b, M @ T3(0, 0, .30), (.75, 1.25, .040), TIMBER, .010, 1)
rounded(b, M @ T3(0, 0, .268), (.68, 1.18, .030), STEEL, .006, 1)
for x in (-.28, .28):
    for y in (-.46, .46):
        sweep(b, [M @ Vector((x, y, .26)), M @ Vector((x, y, .15))], .018, STEEL, 8)
        revolve(b, [(0, -.022), (.060, -.022), (.088, -.016), (.090, 0), (.088, .016), (.060, .022), (0, .022)], [STEEL, RUBBER, RUBBER, RUBBER, RUBBER, STEEL], M @ T3(x, y + .02, .091) @ kit.RZ(20 if y > 0 else 0) @ Matrix.Rotation(math.radians(90), 4, "Y"), 20, closed=False)
sweep(b, smooth([M @ Vector(p) for p in ((-.32, .60, .28), (-.32, .66, .60), (-.32, .72, .98), (-.26, .735, 1.03), (.26, .735, 1.03), (.32, .72, .98), (.32, .66, .60), (.32, .60, .28))], 4), .016, kit.BRONZE, 12)
for v in range(6):                               # a strap in a heap
    r = .15 - .012 * v
    pts = smooth([Vector((.05 + r * math.cos(t) * (1 + .2 * math.sin(v)), .1 + r * .8 * math.sin(t), .3245 + .008 * v + .012 * math.sin(3 * t + v))) for t in np.linspace(0, math.tau, 12)[:-1]], 2, closed=True)
    loft(b, [[M @ (Vector(p) + Z * u) for u in (0, .0035)] + [M @ (Vector(p) * 1 + Vector((-.045 * math.cos(i / len(pts) * math.tau), -.045 * math.sin(i / len(pts) * math.tau), u))) for u in (.0035, 0)] for i, p in enumerate(pts)], STRAP[1], ring=True)
for s in (0, 1):
    g = M @ T3(-.16 + .10 * s, -.40 + .05 * s, .334 + .014 * s) @ kit.RZ(25 + 60 * s)
    rounded(b, g, (.10, .13, .026), home.LEATHER, .012, 2)
    for k in range(4):
        rounded(b, g @ T3(-.036 + .024 * k, .105, 0), (.021, .09, .020), home.LEATHER, .008, 2)
    rounded(b, g @ T3(.065, .03, 0) @ kit.RZ(-35), (.022, .08, .020), home.LEATHER, .008, 2)
block("Collision_Cart", M @ T3(0, .05, .5), (.78, 1.4, 1.0))
M = T3(X0 + .54, 28.86, 0)                       # the good broom, back again
p0, p1 = Vector((X0 + .52, 29.02, .10)), Vector((X0 + .20, 28.86, 1.62))
sweep(b, [p0, p1], .013, TIMBER, 10)
u = (p1 - p0).normalized()
Q = Matrix((Y, u.cross(Y).normalized(), u)).transposed().to_4x4()
Q.translation = p0
rounded(b, Q @ T3(0, 0, -.01), (.40, .060, .045), TIMBER, .010, 1)
for k in range(38):
    box(b, Q @ T3(-.185 + .01 * k, (.012 if k % 2 else -.012), -.062), (.008, .030, .070), STRAP[2])
M = T3(7.9, 21.35, 0)                            # sweepings, and the pan that waits for them
for k in range(40):
    r_ = random.Random(k)
    s = r_.uniform(.006, .022)
    box(b, M @ T3(r_.gauss(0, .11), r_.gauss(0, .08), s * .25 + .003 + .0013 * (k % 13)) @ kit.RZ(r_.uniform(0, 180)), (s * 2, s, s * .5), r_.choice((TIMBER, kit.DARK, STRAP[2], kit.SHADE)))
g = M @ T3(.38, .05) @ kit.RZ(75)
loft(b, [[g @ Vector(p) for p in ((-.15, -.13, .004), (.15, -.13, .004), (.14, .13, .012 + h), (-.14, .13, .012 + h))] for h in (0, .004)], kit.BLUE)
for s in (1, -1):
    rounded(b, g @ T3(s * .146, .01, .030), (.006, .25, .050), kit.BLUE, .002, 1)
rounded(b, g @ T3(0, .135, .045), (.29, .008, .075), kit.BLUE, .002, 1)
sweep(b, [g @ Vector((0, .135, .06)), g @ Vector((0, .30, .10))], .013, kit.BLUE, 10)
for k, (x, y, a, n) in enumerate(((15.3, 39.7, 0, 3), (6.3, 23.75, 90, 2))):       # dunnage: wood that lies under whatever comes next
    for j in range(n):
        for i in range(5 - j):
            rounded(b, T3(x, y) @ kit.RZ(a) @ T3(0, -.28 + .135 * i + .05 * j, .046 + .091 * j) @ kit.RZ(rnd.uniform(-2, 2)), (1.5, .11, .09), TIMBER, .008, 1)
    block(f"Collision_Dunnage_{k + 1}", T3(x, y, .14) @ kit.RZ(a), (1.5, .68, .28))
kit.ball(b, T3(19.9, 40.3, .121), (.121, .121, .121), home.LEATHER, 20)                 # and a ball
block("Collision_Ball", T3(19.9, 40.3, .12), (.2, .2, .24))
finish(b, "Clutter")

# ================================================================ markers, then everything moves to the model's own origin
pad = empty("Pad_01", (RING[0], RING[1], 0), X)
pad["clear_m"] = RING[2]
empty("Entry_01", (2.9, 38.0, LEVEL), X)
for k, (x, y, z, d) in enumerate(((3.3, 28.4, LEVEL, X), (3.2, 35.2, LEVEL, X), (2.4, 17.9, 0, Y), (12.9, 20.9, 0, -Y), (9.8, 21.1, 0, -Y), (6.8, 21.1, 0, -Y), (12.6, 37.6, 0, Y), (9.4, 37.6, 0, Y), (18.2, 23.6, 0, X), (16.2, 23.3, 0, -Y)), 1):
    empty(f"Stand_{k:02d}", (x, y, z), d)
empty("Ship_Origin", (0, 0, 4.3), (0, -1, 0))
for n, (a, b_, c, e) in FIELDS.items():
    o = empty(f"Field_{n:02d}", ((a + c) / 2, (b_ + e) / 2, 0), (0, 1, 0) if e < 30 else (0, -1, 0))
    o["size_m"] = [round(c - a, 2), round(e - b_, 2)]
for o in root.children:
    o.location -= MID
for ob, prop, keys in [v for n in kit.CLIPS for v in kit.CLIPS[n]]:
    if prop == "location" and ob.parent is root:
        for tr in ob.animation_data.nla_tracks:
            for fc in tr.strips[0].action.fcurves:
                for kp in fc.keyframe_points:
                    for h in (kp.co, kp.handle_left, kp.handle_right):
                        h[1] -= MID[fc.array_index]
        keys[:] = [(f, tuple(Vector(v) - MID)) for f, v in keys]
bpy.context.view_layer.update()
kit.tidy(root)
solid_room.close(root, also=[(x - 11.5, y - 29, z) for x in (3, 5.2, 9, 14.8, 18, 20) for y in (21.6, 23.2, 26, 31, 35, 37.6, 40) for z in (1.2, 1.8, LEVEL + 1.7)])
glow = lambda n, m="Cabin light": room_lamps.joined(room_lamps.glowing(n, m))     # noqa: E731
big = [p for p in room_lamps.glowing("BayLights", "Cabin light") if p.area > .5]
lamps.add("Bay", big, 2800, color=(1, .97, .93), alert="dim", toward=-Z, cone=150)
lamps.add("Gallery", [p for p in room_lamps.glowing("GalleryLights", "Cabin light") if p.area > .2], 190, color=home.WARM, alert="dim", toward=-Z, cone=150)
lamps.add("Walk", [p for p in room_lamps.glowing("GalleryTopLights", "Cabin light") if p.area > .2], 190, color=home.WARM, alert="dim", toward=(.5, 0, -1), cone=150)
p = BENCH_LAMP - MID
lamps.add("Bench", room_lamps.Patch(*(np.array(v) for v in ([tuple(p)], [(0, 0, -1)], [.02])), "BelowTheGallery/Cabin light"), 30, color=home.WARM, shape="disc", toward=-Z, sizes=(.14, .14), cone=110)
p = DESK_LAMP - MID
lamps.add("Desk", room_lamps.Patch(*(np.array(v) for v in ([tuple(p)], [(0, 0, -1)], [.02])), "LoadmastersDesk/Cabin light"), 24, color=home.WARM, shape="disc", toward=-Z, sizes=(.14, .14), cone=110)
ready = [q for q in room_lamps.glowing("Fittings", "Emergency light") if q.area > .006]
lamps.add("Emergency", ready, 60 * len(ready), toward=lambda q: (q.normal[0], q.normal[1], -.35), **home.battery)
kit.seats()
lamps.report()
kit.export(root, os.path.join(OUT, "common_resolve_cargo.glb"))
