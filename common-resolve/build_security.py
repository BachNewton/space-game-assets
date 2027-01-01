"""The security room of the Common Resolve: the watch, two cells, and the weapons of the ship behind glass.

    python tools/run_blender.py --shape common-resolve/build_security.py      writes common_resolve_security.glb
    python common-resolve/build_security.py <file.jpg>                        draws its screens and its notice (ordinary Python; the build does it by itself)

Axes as in the ship: bow -Y, port +X, up +Z, with the origin on the floor in the middle of the room; Ship_Origin says where the ship's own origin lies.
Door_33 of common_resolve_hallways.glb closes the opening in the +X wall. Cell_01_Open and Cell_02_Open slide the doors of the cells, which are mechanical:
they hold without power, and open by hand from outside. Weapons_Open swings the four doors of the weapons cabinet. Everything in it is a node of its own,
Weapon_nn, so that a game can hide what somebody took: its extras name the asset. Interact_01 is the watch desk, _02 the cabinet, _03 the lockers for belongings.
"""
import ast
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
SHEET = (2048, 2560)
NOTICE, LABEL = (0, 0, 1024, 1408), (0, 1420, 1024, 200)
PICS = [(1024, 0, 1024, 640), (1024, 640, 1024, 640), (1024, 1280, 1024, 640), (0, 1632, 512, 400), (512, 1632, 512, 400), (0, 2048, 1024, 500)]
LINE, POCKETS = (1024, 2048, 1024, 128), (1024, 2190, 1024, 128)       # what is written on the deck and on the tray


def draw(path):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import console_pictures as cp
    cp.np_ = np
    sheet = Image.new("RGB", SHEET, cp.BACK)
    GREEN = (96, 214, 150)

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
            self.line([(.04, .15), (self.w - .04, .15)], cp.MID, .004)

        def put(self, glow=.3):
            if glow:
                soft = self.im.resize((self.im.width // 4, self.im.height // 4), Image.BOX).filter(ImageFilter.GaussianBlur(3)).resize(self.im.size, Image.BICUBIC)
                self.im = Image.fromarray(np.clip(np.asarray(self.im, float) + glow * np.clip(np.asarray(soft, float) - cp.BACK, 0, None), 0, 255).astype(np.uint8))
            sheet.paste(self.im.resize(self.box[2:], Image.LANCZOS), self.box[:2])

    ink, blue = (26, 32, 42), (24, 62, 128)
    p = Pen(NOTICE, 1, (206, 208, 206))          # what everybody reads who waits here, and whoever is brought in
    p.rect(0, 0, p.w, .135, blue, r=0)
    p.text(.055, .070, "If you are held here", .062, (236, 238, 240))
    for k, (big, small) in enumerate((("You are told why.", "At once, and in your own language."), ("Somebody stands by you.", "You choose who. They may come at any hour."),
                                      ("You are looked after.", "Food, warmth, sleep, and a doctor if you ask."), ("Nobody may hurt you.", "Not to punish you, and not to make you talk."),
                                      ("You are heard within a day.", "By somebody who did not arrest you."))):
        y = .225 + k * .150
        p.dot(.095, y, .038, blue)
        p.text(.095, y + .002, str(k + 1), .050, (236, 238, 240), "mm")
        p.text(.165, y - .020, big, .041, ink)
        p.text(.165, y + .028, small, .0235, (70, 78, 90))
        p.line([(.055, y + .075), (p.w - .055, y + .075)], (150, 156, 162), .002)
    p.text(.055, .955, "This holds for everyone aboard, and for every prisoner.", .0235, ink)
    p.put(0)
    p = Pen(LABEL, 2, (30, 38, 52))
    p.text(p.w / 2, .52, "Weapons: sign for what you take", .33, (222, 228, 234), "mm")
    p.put(0)

    for box, words in ((LINE, "Wait here until you are called"), (POCKETS, "Empty your pockets here")):
        p = Pen(box, 3, (206, 208, 206))
        p.text(p.w / 2, .53, words, .52, ink, "mm")
        p.put(0)
    p = Pen(PICS[5], 16)                         # the record of whoever is searched: what was found, and that they saw it written down
    p.head("Record")
    p.arc(.36, .34, .085, c=cp.SKY, w=.006)
    p.line([(.36, .425), (.36, .70)], cp.SKY, .006)
    for q in (((.18, .50), (.54, .50)), ((.36, .70), (.25, .93)), ((.36, .70), (.47, .93))):
        p.line(q, cp.SKY, .006)
    for k, (n, c) in enumerate((("Name", GREEN), ("Hands, face", GREEN), ("Belongings", cp.GOLD), ("Read and agreed", cp.MID))):
        y = .20 + k * .185
        p.rect(.74, y, p.w - .80, .155, cp.PANEL, c)
        p.text(.79, y + .060, n, .060)
        p.words(.79, y + .108, .70, h=.022)
        p.dot(p.w - .13, y + .078, .026, c)
    p.put()
    p = Pen(PICS[0], 11)                         # the watch: both cells
    p.head("Cells")
    for k in range(2):
        x, c = .05 + k * .775, cp.GOLD if k == 0 else GREEN
        p.rect(x, .19, .735, .76, cp.PANEL, c, t=.006)
        p.text(x + .04, .255, f"B-{k + 1}", .070)
        p.text(x + .695, .255, "Held" if k == 0 else "Free", .055, c, "rm")
        p.line([(x + .06, .62), (x + .06, .36), (x + .67, .36), (x + .67, .62), (x + .06, .62)], cp.MID, .004)
        p.rect(x + .10, .39, .34, .075, cp.DEEP, cp.SKY)
        if k == 0:                               # somebody sits on the bed
            p.dot(x + .30, .455, .020, cp.GOLD)
            p.rect(x + .278, .478, .044, .060, cp.GOLD, r=.018)
            p.line([(x + .06 + .0102 * j, .72 - .055 * math.exp(-((j % 20 - 10) / 1.4) ** 2) + .02 * math.exp(-((j % 20 - 13) / 1.1) ** 2)) for j in range(61)], GREEN, .005)
            p.text(x + .04, .82, "Hearing", .040, cp.MID)
            p.text(x + .695, .82, "14:00", .050, cp.GOLD, "rm")
            p.text(x + .04, .895, "Visitor allowed", .036)
        else:
            p.text(x + .04, .82, "Cleaned", .040, cp.MID)
            p.text(x + .695, .82, "09:20", .050, cp.ICE, "rm")
    p.put()
    p = Pen(PICS[1], 12)                         # what is in the cabinet, and what somebody signed for
    p.head("Cabinet")
    for k, (n, have, all_) in enumerate((("Longreach", 9, 10), ("Stay", 8, 8), ("Fieldglass", 4, 4), ("Stun cells", 21, 24))):
        y = .19 + k * .195
        c = cp.SKY if have == all_ else cp.GOLD
        p.rect(.05, y, p.w - .10, .175, cp.PANEL, c if c == cp.GOLD else cp.MID)
        p.text(.09, y + .060, n, .055)
        p.text(p.w - .10, y + .085, f"{have} / {all_}", .075, c, "rm")
        for j in range(all_):
            p.rect(.09 + j * .040, y + .115, .028, .034, c if j < have else cp.DEEP, r=.005)
    p.put()
    p = Pen(PICS[2], 13)                         # the doors of the ship, deck by deck
    p.head("Doors")
    for k in range(6):
        y = .19 + k * .128
        p.text(.05, y + .050, f"{k + 1}", .060, cp.MID)
        p.line([(.13, y + .050), (p.w - .05, y + .050)], cp.DEEP, .020)
        for j in range(13 - (k * 5) % 6):
            lit = (k, j) in ((1, 4), (4, 7))
            p.rect(.16 + j * .108 + .02 * ((j * k) % 3), y + .020, .042, .060, cp.GOLD if lit else cp.SKY if (j + k) % 4 else cp.MID, r=.008)
    p.put()
    p = Pen(PICS[3], 14)                         # beside a cell's door
    p.text(p.w / 2, .30, "Locked", .20, cp.GOLD, "mm")
    p.rect(.12, .55, p.w - .24, .30, cp.PANEL, cp.GOLD)
    p.text(p.w / 2, .70, "Open", .15, cp.ICE, "mm")
    p.put()
    p = Pen(PICS[4], 15)                         # inside a cell: the hour, and three people to call
    p.text(p.w / 2, .24, "11:42", .26, cp.ICE, "mm")
    for k, n in enumerate(("Help", "Doctor", "Counsel")):
        p.rect(.08, .45 + k * .175, p.w - .16, .150, cp.PANEL, cp.SKY)
        p.text(p.w / 2, .527 + k * .175, n, .090, cp.ICE, "mm")
    p.put()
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
import interior_kit as kit  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from interior_kit import T3, Matrix, Shell, Vector, X, Y, Z, block, clip, empty, facing, finish, flat_at, loft, pivot, revolve, rounded, smooth, sweep  # noqa: E402

OUT = os.environ.get("ROOMS_OUT", HERE)
SHIP_AT = Vector((-6.2, -96.15, -10.6))          # the middle of this room in the ship
A, B, H = 4.60, 4.65, 3.00                       # half the room in x and y, and its height
DOOR = (A, -1.35)

kit.start()
root = kit.new_root("CommonResolveSecurity")
lamps = room_lamps.Lamps(root)
path = os.path.join(tempfile.gettempdir(), "common_resolve_security_pictures.jpg")
subprocess.run(["python", os.path.abspath(__file__), path], check=True)
SCREENS = kit.screen("Security", path, 1.3)
SERVICE = kit.add(kit.material("Display plates", (.5, .5, .5), 0, .6))
kit.picture(SERVICE, bpy.data.images.load(path, check_existing=True), "Base Color")

# the chairs, the screens and the desk are the ones of the briefing room and the bridge
text = open(os.path.join(HERE, "build_briefing.py"), encoding="utf8").read()
for node in ast.parse(text).body:
    if getattr(node, "name", None) in ("framed", "engraved", "from_bridge", "pad", "chair"):
        exec(ast.get_source_segment(text, node))
bridge = from_bridge("NOSE", "TOP_RAIL", "SEATED_PROFILE", "DESK_MATS", "turned", "top_at", "knob", "rocker", "desk", "dress")     # noqa: F821
duty_kit.use(bridge)
rng = random.Random(8)

# ================================================================ the room
S = Shell([(-A, -B), (A, -B), (A, B), (-A, B)], 0, H, kit.profile(H, "BLUE"), [dict(at=DOOR, w=1.30, z0=0, z1=2.25)], convex=.20, runner=.75, seams=1.15)
S.build("Room")
S.collide("Room")
wall = lambda x, y, up: S.at(x, y) @ facing((0, 0, up), -Y)     # noqa: E731
b = bmesh.new()
S.rib(b, 1.10, -B, B, wide=.14, proud=.060)
finish(b, "Ribs")


def poster(bm, m, rect, w, h):
    """A printed plate in a cast frame. m: its middle on the wall."""
    at = flat_at(m @ T3(-w / 2, -h / 2))
    loft(bm, [kit.ring_of(at, 0, w, 0, h, g, l, .008, m=1) for g, l in ((.030, -.006), (.030, .022), (.027, .027), (.021, .029), (.006, .029), (.001, .026), (0, .020), (0, .008))], kit.SHADE, cap=False)
    engraved(bm, at, w, h, rect, .012)           # noqa: F821
    for x in (-1, 1):
        for y in (-1, 1):
            kit.fastener(bm, m @ T3(x * (w / 2 + .0135), y * (h / 2 + .0135), .0285), .005)


# ================================================================ two cells: everything inside can be seen, except who sits behind the screen in the corner
FRONT, CELLS, HEAD = 2.30, ((-A, -1.90), (-1.80, .85)), 2.26     # where their glass stands, from where to where each reaches, and where the glass ends
DOOR_W = .92
b = bmesh.new()
for x in (-1.85, .90):                           # the walls beside them
    rounded(b, T3(x, (FRONT + B) / 2, H / 2 - .005), (.10, B - FRONT + .09, H - .03), kit.PALE, .006, 2)
    for s in (1, -1):
        rounded(b, T3(x + s * .0500, (FRONT + B) / 2 + .02, .92), (.012, B - FRONT - .06, .034), kit.BRONZE, .004)
        rounded(b, T3(x + s * .0490, (FRONT + B) / 2 + .02, .050), (.018, B - FRONT - .06, .10), kit.DARK, .004)
    block(f"Collision_CellWall_{1 if x < 0 else 2}", T3(x, (FRONT + B) / 2, H / 2), (.10, B - FRONT + .1, H))
for k, (x0, x1) in enumerate(CELLS, 1):
    post, d0 = x1 - .07, x1 - .14 - DOOR_W       # a post at the end, and where the door begins
    for x in (post, d0 - .05):
        rounded(b, T3(x, FRONT, HEAD / 2), (.14 if x == post else .10, .13, HEAD), kit.SHADE, .012, 3)
    rounded(b, T3((x0 + x1) / 2, FRONT, (HEAD + H) / 2 - .004), (x1 - x0 + .02, .13, H - HEAD - .03), kit.PEARL, .012, 3)
    rounded(b, T3((x0 + x1) / 2, FRONT - .066, HEAD + .050), (x1 - x0 - .06, .010, .020), kit.BRONZE, .003)
    w = d0 - .10 - x0
    c = x0 + w / 2
    rounded(b, T3(c, FRONT, .28), (w + .02, .09, .56), kit.PALE, .010, 3)
    for s in (1, -1):
        rounded(b, T3(c, FRONT + s * .046, .28), (w - .16, .006, .36), kit.BLUE, .0025)
        rounded(b, T3(c, FRONT + s * .028, .575), (w + .01, .034, .040), kit.BRONZE, .010, 3)          # glazing beads, and the glass between them
        rounded(b, T3(c, FRONT + s * .028, HEAD - .012), (w + .01, .034, .040), kit.BRONZE, .010, 3)
        duty_kit.grab(b, [Vector((x, FRONT + s * d, 1.02)) for x, d in ((d0 - .16, .030), (d0 - .162, .085), (x0 + .74, .085), (x0 + .738, .030))], .013, kit.BRONZE)
    rounded(b, T3(c, FRONT, (HEAD + .56) / 2), (w + .01, .024, HEAD - .56), kit.GLASS, .002, 1)
    m = T3(x0 + .37, FRONT, 1.045)               # a drawer through the glass: food, books and letters go through it
    rounded(b, m, (.44, .30, .19), kit.SHADE, .014, 3)
    for s in (1, -1):
        q = m @ facing((0, s * .150, 0), Y * s)
        kit.plate(b, flat_at(q @ T3(-.18, -.075)), .36, .15, kit.PEARL, .008, .014, pull=False)
        kit.pull(b, q @ T3(0, .020, .008), .16)
        kit.button(b, q @ T3(.140, -.045, .0082), .0085, kit.FIELD)
    rounded(b, T3(x0 + .37, FRONT - .225, .932), (.48, .31, .020), kit.EDGE, .008, 3)                  # and a ledge in front of it
    for s in (1, -1):
        sweep(b, smooth([Vector((x0 + .37 + s * .19, FRONT - q, z)) for q, z in ((.055, .72), (.14, .80), (.30, .922))], 5), .011, kit.BRONZE, 14)
    kit.box(b, T3(d0 + DOOR_W / 2, FRONT + .03, -.004), (DOOR_W + .02, .22, .016), kit.BRONZE, .003)   # threshold
    rounded(b, T3(d0 + DOOR_W / 2, FRONT - .068, HEAD + .16), (.46, .014, .040), kit.SHADE, .005)       # held, free, or open
    rounded(b, T3(d0 + DOOR_W / 2, FRONT - .077, HEAD + .16), (.42, .008, .018), kit.SIGNAL, .003, 1)
    kit.stencil(b, facing((c, FRONT - .066, HEAD + .25), -Y), f"B-{k}", .13)
    m = facing((post, FRONT - .066, 1.30), -Y)
    rounded(b, m @ T3(0, 0, .004), (.118, .22, .014), kit.PEARL, .005, 3)
    framed(b, flat_at(m @ T3(-.045, -.005, .0112)), .090, .0703, 3, r=.006, rim=.004, high=.003, bend=1, mat=kit.BRONZE)      # noqa: F821
    for j in range(2):
        kit.button(b, m @ T3(-.022 + .044 * j, -.050, .0110), .0095, (kit.FIELD, kit.RED)[j])
    block(f"Collision_CellFront_{k}", T3((x0 + d0) / 2, FRONT, H / 2), (d0 - x0, .13, H))
    block(f"Collision_CellPost_{k}", T3(post, FRONT, H / 2), (.14, .13, H))
    block(f"Collision_CellHead_{k}", T3(d0 + DOOR_W / 2, FRONT, (HEAD + H) / 2), (DOOR_W, .13, H - HEAD))
    block(f"Collision_Ledge_{k}", T3(x0 + .37, FRONT - .22, .98), (.50, .34, .24))

    p = pivot(f"Cell_{k:02d}", (d0, FRONT + .098, 0))                          # the door: a frame of its own, a window, three bolts
    d = bmesh.new()
    c_, L, hi = DOOR_W / 2, DOOR_W + .06, HEAD + .03
    for x in (-.03 + .05, DOOR_W + .03 - .05):
        rounded(d, T3(x, 0, hi / 2 + .006), (.10, .046, hi - .012), kit.PEARL, .008, 3)
    for z, h_ in ((.30, .56), (1.03, .16), (hi - .07, .14)):
        rounded(d, T3(c_, 0, z), (L - .18, .044, h_), kit.PEARL, .006, 3)
    for z0, z1 in ((.57, .96), (1.10, hi - .13)):
        rounded(d, T3(c_, 0, (z0 + z1) / 2), (L - .18, .018, z1 - z0), kit.GLASS, .002, 1)
        for s in (1, -1):
            rim = [(g, l) for g, l in ((.001, .004), (.001, .019), (-.006, .024), (-.014, .019), (-.014, .004))]
            at = flat_at(facing((c_, 0, z0), Y * s) @ T3(-(L - .20) / 2))
            loft(d, [kit.ring_of(at, 0, L - .20, 0, z1 - z0, g, l, .02) for g, l in rim], kit.BRONZE, cap=False)
    for s in (1, -1):
        m = facing((c_, s * .0225, 0), Y * s)
        for z in (.12, .16, .48):
            rounded(d, m @ T3(0, z), (L - .26, .016, .004), kit.BLUE if z < .4 else kit.BRONZE, .001, 1)
        q = m @ T3(s * .33, 1.03, .0005)         # a sunk pull, so that the door can slide behind the glass
        framed(d, flat_at(q @ T3(-.075, -.030)), .15, .060, r=.024, rim=.006, high=.004, fill=kit.DARK, bend=1, mat=kit.BRONZE)      # noqa: F821
        framed(d, flat_at(m @ T3(-.13, .25)), .26, .14, r=.012, rim=.005, high=.004, fill=kit.SHADE, bend=1, mat=kit.SHADE)          # noqa: F821
        kit.vent(d, flat_at(m @ T3(-.11, .265, .002)), .22, .11, 5)
        for z in (.40, 1.03, 2.16):
            for x in (-.40, .40):
                kit.fastener(d, m @ T3(x, z, .0008), .007)
    for z in (.40, 1.03, 1.85):                  # its bolts, which run into the post
        rounded(d, T3(DOOR_W + .030, 0, z), (.018, .026, .060), kit.BRONZE, .005)
    finish(d, f"Cell_{k:02d}_Door", p)
    block(f"Collision_Cell_{k:02d}", T3(c_, 0, HEAD / 2), (L, .05, HEAD), p)
    clip(f"Cell_{k:02d}_Open", p, "location", [(1, (d0, FRONT + .098, 0)), (30, (d0 - DOOR_W + .01, FRONT + .098, 0))])
finish(b, "Cells")

for k, (x0, x1) in enumerate(CELLS, 1):
    b = bmesh.new()
    x, y = x0 + .14 + .96, B - .45               # a bed with a real mattress
    rounded(b, T3(x, y, .215), (1.86, .68, .37), kit.PALE, .012, 3)
    rounded(b, T3(x, y, .020), (1.80, .62, .06), kit.DARK, .006)
    rounded(b, T3(x, y - .015, .420), (1.94, .80, .050), kit.SHADE, .016, 4)
    for s in (1, -1):                            # drawers for what one may keep
        kit.plate(b, flat_at(facing((x + s * .46, y - .340, .215), -Y) @ T3(-.40, -.125)), .80, .25, kit.PEARL, .008, .016)
    sweep(b, smooth([Vector(q) for q in ((x - .90, y - .417, .430), (x - .6, y - .436, .436), (x + .6, y - .436, .436), (x + .90, y - .417, .430))], 4), .010, kit.BRONZE, 12)
    rounded(b, T3(x, y - .01, .505), (1.88, .74, .125), kit.SOFT, .040, 5)
    for s in (1, -1):
        rim = kit.flat_ring(1.80, .66, .05)
        sweep(b, [Vector((x + u, y - .01 + v, .505 + s * .052)) for u, v in rim + rim[:1]], .0045, kit.BLUE, 8, cap=False)
    kit.cushion(b, T3(x - .70, y, .560) @ kit.RZ(4 * k), .34, .52, .115, kit.PEARL, .05, k, 22, 20)
    if k == 1:                                   # the blanket as somebody left it this morning
        us, vs = np.linspace(-.18, .90, 44), np.linspace(-.42, .39, 34)
        rows = []
        for u in us:
            row = []
            for v in vs:
                fold = .034 * max(0, 1 - abs(u + .10 + .10 * math.sin(4 * v)) / .09) + .013 * math.sin(9 * u + 5 * v) * math.sin(6 * v + 1) + .007 * math.sin(23 * u - 9 * v)
                drop = max(0, -.355 - v)
                row.append(Vector((x + u + .03 * math.sin(5 * v), y + max(v, -.395) - .010 * math.sin(14 * u) * (drop > 0), .580 + max(0, fold) - 2.6 * drop)))
            rows.append(row)
        kit.cloth(b, rows, .006, kit.BLANKET)
    else:                                        # and as one finds it
        for j, (w, d_) in enumerate(((.46, .60), (.45, .59), (.455, .595))):
            rounded(b, T3(x + .62, y, .586 + j * .036) @ kit.RZ(.6 * j), (w, d_, .034), kit.BLANKET, .015, 4)
        rounded(b, T3(x + .60, y, .692), (.24, .36, .014), kit.PEARL, .005, 3)
    m = wall(x, B, 1.34)                         # a shelf with a lamp to read by
    rounded(b, m @ T3(0, 0, .095), (1.30, .030, .19), kit.SHADE, .010, 3)
    rounded(b, m @ T3(0, -.022, .150), (1.10, .016, .030), kit.LIT, .005)
    rounded(b, m @ T3(0, .020, .184), (1.28, .014, .008), kit.BRONZE, .003)
    books = ((.030, .215, "UMBER"), (.024, .195, "TEAL"), (.036, .205, "BLUE"), (.020, .180, "RED"))[:4 if k == 1 else 3]
    u = -.58
    for w, h_, mat in books:
        rounded(b, m @ T3(u + w / 2, .015 + h_ / 2, .095), (w, h_, .145), getattr(kit, mat), .004, 2)
        rounded(b, m @ T3(u + w / 2, .015 + h_ / 2, .0925), (w - .006, h_ + .0015, .146), kit.PEARL, .001, 1)
        u += w + .0015
    if k == 1:
        q = m @ T3(.40, .015, .10)
        revolve(b, [(0, .001), (.032, .001), (.036, .006), (.038, .085), (.0365, .088), (.034, .084), (.032, .010), (0, .008)], kit.BLUE, q @ Matrix.Rotation(-math.pi / 2, 4, "X"), 36, closed=False)
    m = wall(x1 - .36 - .36, B, 1.44)            # the hour, and whom one may call
    framed(b, flat_at(m @ T3(-.16, -.125, .0)), .32, .25, 4, r=.014, rim=.014, high=.010, bend=1, mat=kit.SHADE)     # noqa: F821
    x, y = x1 - .36, B - .30                     # the corner to wash in
    rounded(b, T3(x, B - .105, .52), (.56, .16, 1.02), kit.PALE, .014, 3)
    rounded(b, T3(x, B - .12, 1.035), (.58, .20, .030), kit.SHADE, .010, 3)
    revolve(b, [(0, .02), (.105, .02), (.115, .05), (.120, .16), (.165, .30), (.190, .385), (.192, .402), (.180, .410), (.150, .408), (.135, .395), (.110, .29), (.06, .24), (0, .235)], kit.PEARL, T3(x, B - .40), 56, closed=False)
    revolve(b, [(.118, .412), (.120, .424), (.150, .430), (.182, .424), (.186, .412)], kit.DARK, T3(x, B - .40), 56, closed=False)
    rounded(b, facing((x, B - .190, .62), (0, -1, .10)), (.35, .36, .020), kit.DARK, .009, 3)
    q = facing((x, B - .186, .90), -Y)
    kit.button(b, q @ T3(.18, 0, 0), .016, kit.FIELD)
    revolve(b, [(.150, .0), (.155, .006), (.148, .008), (.10, -.028), (.02, -.045), (0, -.045)], kit.PEARL, T3(x - .03, B - .155, 1.050) @ Matrix.Diagonal((1, .48, 1, 1)), 44, closed=False)
    sweep(b, smooth([Vector((x + .17, B - .06, 1.045)), Vector((x + .17, B - .065, 1.14)), Vector((x + .12, B - .10, 1.165)), Vector((x + .07, B - .13, 1.145))], 6), .010, kit.BRONZE, 16)
    rounded(b, T3(x - .05, B - .74, .66), (.62, .030, 1.12), kit.SOFT, .012, 3)                        # the screen in front of it
    sweep(b, smooth([Vector((x - .37, B - .74, .10)), Vector((x - .37, B - .74, 1.16)), Vector((x - .33, B - .74, 1.235)), Vector((x - .25, B - .74, 1.240)), Vector((x + .31, B - .74, 1.240))], 5), .014, kit.BRONZE, 16)
    revolve(b, [(.040, 0), (.040, .008), (.030, .014), (.016, .018), (.016, .12)], kit.BRONZE, T3(x - .37, B - .74, 0), 32, closed=False)
    lens = T3((x0 + x1) / 2, FRONT + .95, H - .022)
    rounded(b, lens, (1.20, .30, .030), kit.SHADE, .012, 3)
    rounded(b, lens @ T3(0, 0, -.014), (1.10, .20, .012), kit.LIT, .004)
    finish(b, f"Cell_{k:02d}_Room")
    x = x0 + 1.10
    block(f"Collision_Bed_{k:02d}", T3(x, B - .45, .29), (1.94, .80, .57))
    block(f"Collision_Wash_{k:02d}", T3(x1 - .36, B - .20, .53), (.58, .40, 1.05))
    block(f"Collision_Screen_{k:02d}", T3(x1 - .41, B - .74, .62), (.66, .05, 1.24))
    empty(f"Bed_{k:02d}", (x, B - .45, .57), (1, 0, 0))
    kit.SEATS.append(((x + .25, B - .62, 0), Vector((0, -1, 0)), None))

b = bmesh.new()                                  # a game that two people play through the glass: one on watch, one inside
m = T3(CELLS[0][0] + .37, FRONT - .225, .942) @ kit.RZ(3)
rounded(b, m @ T3(0, 0, .0045), (.236, .236, .009), kit.UMBER, .003, 3)
for i in range(8):
    for j in range(8):
        rounded(b, m @ T3((i - 3.5) * .0265, (j - 3.5) * .0265, .0094), (.0258, .0258, .0026), (kit.DARK, kit.PEARL)[(i + j) % 2], .0006, 1)
MEN = {"p": ((.0092, .0), (.0092, .003), (.0060, .006), (.0036, .016), (.0058, .018), (.0056, .022), (.0035, .026), (0, .027)),
       "r": ((.0100, .0), (.0100, .004), (.0066, .007), (.0060, .022), (.0085, .025), (.0085, .031), (.0055, .031), (.0050, .028), (0, .028)),
       "n": ((.0100, .0), (.0100, .004), (.0060, .007), (.0045, .016), (.0080, .022), (.0060, .032), (.0020, .035), (0, .035)),
       "b": ((.0100, .0), (.0100, .004), (.0060, .007), (.0040, .022), (.0066, .026), (.0058, .033), (.0016, .039), (0, .040)),
       "q": ((.0105, .0), (.0105, .005), (.0065, .008), (.0045, .030), (.0085, .036), (.0060, .040), (.0030, .042), (0, .046)),
       "k": ((.0110, .0), (.0110, .005), (.0070, .008), (.0050, .034), (.0088, .038), (.0078, .044), (.0020, .046), (.0020, .053), (0, .053))}
for row, rank in enumerate(("r.bqk..r", "ppp..ppp", "..np.n..", "....p...", "..B.P...", "..NP.N..", "PPP..PPP", "R.BQ.RK.")):
    for col, c in enumerate(rank):
        if c != ".":
            revolve(b, [(r, z + .0107) for r, z in MEN[c.lower()]], kit.BRONZE if c.isupper() else kit.BLUE, m @ T3((col - 3.5) * .0265, (3.5 - row) * .0265), 20, closed=False)
for j in range(3):                               # what each has lost
    revolve(b, [(r, z + .0002) for r, z in MEN["pnp"[j]]], (kit.BRONZE, kit.BLUE, kit.BLUE)[j], m @ T3(-.145 + .29 * (j > 0), -.06 + .035 * j, 0), 20, closed=False)
finish(b, "Game")

# ================================================================ the weapons of the ship: behind glass, counted, and signed for
MID, BAY, DEEP, TALL = -1.90, .92, .50, 2.12
F = S.at(MID, -B)                                # X to the right of whoever stands before it, -Y towards them
b = bmesh.new()
W = 4 * BAY + .08
rounded(b, F @ T3(0, -.045, TALL / 2), (W, .05, TALL), kit.DARK, .004)
for k in range(5):
    rounded(b, F @ T3((k - 2) * BAY, -DEEP / 2 - .02, TALL / 2), (.06 if k % 4 else .08, DEEP - .04, TALL - .01), kit.SHADE, .006)
for z, h_ in ((.05, .10), (TALL - .03, .07)):
    rounded(b, F @ T3(0, -DEEP / 2 - .01, z), (W + .02, DEEP, h_), kit.SHADE, .012, 3)
rounded(b, F @ T3(0, -DEEP / 2 + .02, TALL + .105), (W - .10, DEEP - .10, .20), kit.PEARL, .030, 4)
q = F @ facing((0, -DEEP + .030, TALL + .105), -Y)
rounded(b, q @ T3(0, 0, .002), (.92, .165, .010), kit.BRONZE, .004)
engraved(b, flat_at(q @ T3(-.40, -.078)), .80, .15625, LABEL, .0080)            # noqa: F821
for k in range(4):                               # a light in every bay, over what hangs there
    rounded(b, F @ T3((k - 1.5) * BAY, -DEEP + .085, TALL - .075), (BAY - .12, .030, .022), kit.LIT, .006)
for k in (0, 1):                                 # rifles stand in racks: a foot that holds the stock, a fork for the barrel
    x = (k - 1.5) * BAY
    rounded(b, F @ T3(x, -.24, .87), (BAY - .07, .30, .045), kit.EDGE, .010, 3)
    rounded(b, F @ T3(x, -.105, 1.60), (BAY - .07, .050, .060), kit.EDGE, .010, 3)
    for j in range(5):
        u = x + (j - 2) * .158
        for s in (1, -1):
            rounded(b, F @ T3(u + s * .052, -.185, 1.60), (.016, .14, .046), kit.SOFT, .006, 3)
            rounded(b, F @ T3(u + s * .047, -.23, .905), (.010, .20, .034), kit.SOFT, .004)
        rounded(b, F @ T3(u, -.386, .893), (.014, .008, .010), kit.FIELD, .003)
    for j in range(3):                           # what they need: cells and tools in drawers
        kit.plate(b, flat_at(F @ facing((x, -.38, .245 + j * .235), -Y) @ T3(-.405, -.108)), .81, .216, kit.PEARL, .008, .014)
    rounded(b, F @ T3(x, -.235, .46), (BAY - .08, .285, .74), kit.PALE, .006)
x = .5 * BAY
for z in (.34, .86, 1.38):                       # staves on pegs, and under them the cells on charge
    rounded(b, F @ T3(x, -.085, z + .10), (BAY - .08, .030, .30 if z > .5 else .36), kit.EDGE, .008)
for j in range(24):
    u, z = x + (j % 8 - 3.5) * .095, .30 + j // 8 * .115
    q = F @ facing((u, -.10, z), -Y)
    framed(b, flat_at(q @ T3(-.036, -.046)), .072, .092, r=.008, rim=.004, high=.004, fill=kit.DARK, bend=1, mat=kit.SHADE)     # noqa: F821
    if j not in (5, 6, 20):
        rounded(b, q @ T3(0, 0, .022), (.044, .066, .044), kit.BLUE, .006, 3)
        rounded(b, q @ T3(0, .020, .0445), (.026, .010, .004), kit.FIELD, .0015, 1)
    else:
        rounded(b, q @ T3(0, .030, .003), (.012, .006, .004), kit.BRONZE, .001, 1)
x = 1.5 * BAY
for z in (.62, 1.12, 1.62):                      # shelves: eyes of the watch, soft restraints, helmets
    rounded(b, F @ T3(x, -.25, z), (BAY - .07, .38, .024), kit.EDGE, .008, 3)
for j in range(4):
    for s in (1, -1):
        q = F @ T3(x + (j - 1.5) * .20 + s * .030, -.26, .634) @ kit.RZ(8 * s)
        sweep(b, [q @ Vector((.040 * math.cos(a), .052 * math.sin(a), .024)) for a in np.linspace(0, math.tau, 33)], .0115, kit.CLOTH, 14, cap=False)
        rounded(b, q @ T3(0, -.060, .024), (.030, .018, .034), kit.BRONZE, .005)
for j in range(3):
    q = F @ T3(x + (j - 1) * .27, -.25, .112) @ Matrix.Rotation(.06 * (j - 1), 4, "Z")
    revolve(b, [(.112, .03), (.120, .035), (.122, .08), (.118, .15), (.100, .205), (.066, .240), (.025, .253), (0, .254)], [kit.DARK, kit.BRONZE] + [kit.BLUE] * 5, q @ Matrix.Diagonal((1, 1.16, 1, 1)), 56, closed=False)
    for s in (1, -1):
        sweep(b, smooth([q @ Vector((s * .113, .02, .045)), q @ Vector((s * .105, -.04, .010)), q @ Vector((s * .05, -.10, .004)), q @ Vector((0, -.115, .004))], 5), .006, kit.DARK, 10)
    v = [q @ Vector((1.02 * .120 * math.cos(a), 1.02 * .139 * math.sin(a), 0)) for a in np.linspace(math.radians(208), math.radians(332), 20)]
    loft(b, [[p + Z * z + (p - q @ Vector((0, 0, 0))).normalized() * o for z, o in ((.060, .004), (.145, .002), (.145, -.004), (.060, -.002))] for p in v], kit.TINT)
finish(b, "Cabinet")
block("Collision_Cabinet", F @ T3(0, -DEEP / 2, (TALL + .2) / 2), (W, DEEP - .02, TALL + .2))


def carried(name):
    """A thing of the crew's equipment as one mesh in the ship's own materials, as it lies in the hand: muzzle or tip along -Y, top up."""
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "equipment", name + ".glb"))
    new = [o for o in bpy.data.objects if o not in old]
    bpy.context.view_layer.update()
    keys = {m.name: k for k, m in enumerate(kit.MATS)}
    b = bmesh.new()
    for o in new:
        if o.type == "MESH" and not o.name.startswith(("Collision", "Icosphere")):
            n = len(b.faces)
            b.from_mesh(o.data)
            b.faces.ensure_lookup_table()
            vs = {v for f in b.faces[n:] for v in f.verts}
            for v in vs:
                v.co = o.matrix_world @ v.co
            for f in b.faces[n:]:
                m = o.data.materials[f.material_index].name.split(".")[0]
                f.material_index = kit.TINT if m == "Displays" else keys[m]
    ids = [o.name for o in new]
    for o in ids:
        bpy.data.objects.remove(bpy.data.objects[o])
    ob = finish(b, "Shared_" + name, recalc=False)
    mesh = ob.data
    bpy.data.objects.remove(ob)
    return mesh


RIFLE, STAVE, GLASS_ = (carried(n) for n in ("longreach", "stay", "fieldglass"))
# the barrel or tip (-Y) points up, and the top (+Z) to the wall
RISE = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0))).to_4x4()
n = 0


def hang(mesh, m, asset):
    global n
    n += 1
    kit.place(f"Weapon_{n:02d}", mesh, m)["asset"] = asset


for k in (0, 1):
    for j in range(5):
        if (k, j) != (1, 3):                     # one is out, and its place says so
            hang(RIFLE, F @ T3((k - 1.5) * BAY + (j - 2) * .158, -.300, .893 + .347) @ RISE, "longreach")
for j in range(8):
    hang(STAVE, F @ T3(.5 * BAY + (j % 4 - 1.5) * .20, -.165, (1.02 if j < 4 else 1.54) - .05) @ RISE, "stay")
for j in range(4):
    hang(GLASS_, F @ T3(1.5 * BAY + (j - 1.5) * .20, -.27, 1.706) @ kit.RZ(180), "fieldglass")
b = bmesh.new()                                  # the tag in the empty place, and pegs under the staves
q = F @ facing((.5 * -BAY + .158, -.215, 1.06), -Y)
rounded(b, q, (.060, .100, .003), kit.PEARL, .001, 2)
sweep(b, [q @ Vector((.008 * math.cos(a), .056 + .010 * math.sin(a), .001)) for a in np.linspace(0, math.tau, 17)], .0012, kit.DARK, 8, cap=False)
for v in (.026, .012, -.002, -.016):
    sweep(b, [q @ Vector((u, v + .002 * math.sin(700 * u), .0021)) for u in np.linspace(-.022, .010 + .4 * v, 16)], .0006, kit.BLUE, 5)
for j in range(8):
    u, z = .5 * BAY + (j % 4 - 1.5) * .20, (1.02 if j < 4 else 1.54) - .05
    for s in (1, -1):
        rounded(b, F @ T3(u + s * .040, -.135, z + .03), (.012, .11, .030), kit.BRONZE, .005)
finish(b, "CabinetTags")
for k in range(4):                               # four doors of armored glass
    s = 1 if k % 2 else -1                       # the side that its hinges are on
    hinge = F @ T3((k - 1.5) * BAY + s * (BAY / 2 - .006), -DEEP - .022, 0)
    p = pivot(f"CabinetDoor_{k + 1:02d}", hinge.translation, rot=hinge.to_euler())
    d, w = bmesh.new(), BAY - .012
    M = T3(-s * w / 2, 0, 0)
    z0, z1 = .085, TALL - .045
    for u in (-1, 1):
        rounded(d, M @ T3(u * (w / 2 - .040), 0, (z0 + z1) / 2), (.080, .040, z1 - z0), kit.PEARL, .008, 3)
    for z in (z0 + .04, .775, z1 - .04):
        rounded(d, M @ T3(0, 0, z), (w - .15, .038, .080), kit.PEARL, .006, 3)
    for a, c in ((z0 + .07, .745), (.805, z1 - .07)):
        rounded(d, M @ T3(0, 0, (a + c) / 2), (w - .15, .016, c - a), kit.GLASS, .002, 1)
        for t in (1, -1):
            at = flat_at(M @ facing((0, 0, a + .01), Y * t) @ T3(-(w - .18) / 2))
            loft(d, [kit.ring_of(at, 0, w - .18, 0, c - a - .02, g, l, .018) for g, l in ((.012, .004), (.012, .020), (.005, .024), (-.004, .019), (-.004, .004))], kit.SHADE, cap=False)
    q = M @ facing((-s * (w / 2 - .040), -.020, 1.06), -Y)
    duty_kit.grab(d, [q @ Vector(v) for v in ((0, -.13, 0), (0, -.128, .045), (0, .128, .045), (0, .13, 0))], .011, kit.BRONZE)
    q = M @ facing((-s * (w / 2 - .040), -.020, 1.30), -Y)
    rounded(d, q @ T3(0, 0, .004), (.056, .090, .012), kit.DARK, .004, 3)
    kit.button(d, q @ T3(0, .020, .010), .011, kit.FIELD)
    rounded(d, q @ T3(0, -.020, .0105), (.030, .005, .003), kit.BRONZE, .001, 1)
    for z in (.30, 1.10, 1.86):
        revolve(d, [(0, -.055), (.011, -.055), (.013, -.052), (.013, .052), (.011, .055), (0, .055)], kit.BRONZE, T3(s * .002, -.012, z), 24, closed=False)
    finish(d, p.name + "_Leaf", p)
    block(f"Collision_{p.name}", M @ T3(0, 0, (z0 + z1) / 2), (w, .04, z1 - z0), p)
    a = hinge.to_euler().z
    clip("Weapons_Open", p, "rotation_euler", [(1, (0, 0, a)), (30, (0, 0, a + s * math.radians(88)))])

# ================================================================ the watch: whoever sits here sees the way in, both cells and the cabinet
AT, FACE = Vector((-2.95, -.70, 0)), 8
f = Vector((math.cos(math.radians(FACE)), math.sin(math.radians(FACE)), 0))
K = AT - f * .35
b = bmesh.new()
bridge["desk"](b, K[:2], .66, FACE, -50, 50)
bridge["dress"](b, K[:2], .66, FACE, [(-31, 14, 1, 3), (0, 14, 0, 4), (31, 14, 2, 3)])
duty_kit.armour(b, K[:2], .66, FACE, -50, 50)
finish(b, "Console_Watch")
for k, a in enumerate((-34, 0, 34), 1):
    t = math.radians(FACE + a)
    block(f"Collision_Console_{k}", Matrix.Translation(K + Vector((math.cos(t), math.sin(t), 0)) * 1.04) @ Matrix.Rotation(t, 4, "Z") @ T3(0, 0, .52), (.74, .72, 1.04))
mesh = kit.again("Chair", chair)                 # noqa: F821
TABLE = Vector((2.85, 3.30, 0))                  # and a table to talk at, with nobody above anybody else
PLACES = [(AT.x, AT.y, FACE, 75), (TABLE.x, TABLE.y - .78, 90, 60), (TABLE.x - .42, TABLE.y + .74, -90, 45), (TABLE.x + .42, TABLE.y + .74, -90, -45)]
for k, (x, y, a, way) in enumerate(PLACES, 1):
    hold = pivot(f"Chair_{k:02d}", (x, y, 0), rot=(0, 0, math.radians(a + 90)))
    ob = bpy.data.objects.new(f"Chair_{k:02d}_Mesh", mesh)
    bpy.context.collection.objects.link(ob)
    ob.parent = hold
    block(f"Collision_Chair_{k:02d}", T3(0, .03, .52), (.60, .58, 1.04), hold)
    a0 = math.radians(a + 90)
    clip(f"Seat_{k:02d}_Turn", hold, "rotation_euler", [(1, (0, 0, a0)), (30, (0, 0, a0 + math.radians(way)))])
    kit.SEATS.append(((x, y, 0), Vector((math.cos(a0 - math.pi / 2), math.sin(a0 - math.pi / 2), 0)), None))
b = bmesh.new()
m = Matrix.Translation(TABLE)
kit.slab(b, m @ T3(0, 0, .745), 1.50, .78, .034, kit.EDGE, .14, edge=.010)
ring = kit.flat_ring(1.50, .78, .14, .0015)
sweep(b, [m @ Vector((x, y, .728)) for x, y in ring + ring[:1]], .0055, kit.BRONZE, 12, cap=False)
ring = kit.flat_ring(1.36, .64, .09)
sweep(b, [m @ Vector((x, y, .7455)) for x, y in ring + ring[:1]], .0014, kit.BRONZE, 6, cap=False)
for s in (1, -1):
    c = m @ T3(s * .44, 0, 0)
    revolve(b, [(.20, 0), (.20, .014), (.192, .022), (.12, .032), (.062, .065), (.050, .12), (.050, .62), (.072, .67), (.15, .705), (.155, .712)], [kit.DARK] * 5 + [kit.SHADE] * 2 + [kit.BRONZE] * 2, c, 56, closed=False)
    for a in range(6):
        kit.fastener(b, c @ T3(.165 * math.cos(math.tau * a / 6), .165 * math.sin(math.tau * a / 6), .0262), .010)
q = m @ T3(0, .02, .7455)                        # it writes down what both sides say, and both can see that it does
revolve(b, [(.062, .0), (.062, .010), (.056, .016), (.030, .020), (.028, .018), (.014, .018), (.012, .021), (0, .021)], [kit.SHADE, kit.SHADE, kit.BRONZE, kit.BRONZE, kit.DARK, kit.FIELD, kit.FIELD], q, 48, closed=False)
for s in (1, -1):
    c = m @ T3(s * .46, -s * .20 + .02, .7455)   # water for whoever is asked
    revolve(b, [(0, .001), (.030, .001), (.033, .004), (.037, .092), (.0355, .094), (.0325, .088), (.029, .008), (0, .007)], kit.SOFT, c, 40, closed=False)
q = m @ T3(-.30, .20, .7500) @ kit.RZ(186)
rounded(b, q, (.235, .165, .010), kit.SHADE, .0045, 2)
framed(b, flat_at(q @ T3(-.105, -.070, .0050)), .21, .140, 0, r=.008, rim=.004, high=.0022, bend=1, mat=kit.EDGE)            # noqa: F821
finish(b, "Table")
block("Collision_Table", m @ T3(0, 0, .37), (1.50, .78, .75))

# ================================================================ between the door and the watch: where people wait, are searched and recorded, and sit
b = bmesh.new()
m = Matrix.Translation(K)
span = (math.radians(FACE - 36), math.radians(FACE + 36))
revolve(b, [(2.560, -.002), (2.561, .0025), (2.569, .0035), (2.571, .0035), (2.571, .0030), (2.639, .0030), (2.639, .0035), (2.641, .0035), (2.649, .0025), (2.650, -.002)], [kit.BRONZE] * 4 + [kit.PEARL] + [kit.BRONZE] * 4, m, 160, closed=False, arc=span)
q = m @ kit.RZ(FACE + 90) @ T3(0, -2.86)         # read from the side that people come from
rounded(b, q @ T3(0, 0, .0010), (1.34, .1750, .004), kit.BRONZE, .0015, 1)
engraved(b, flat_at(q @ T3(-.64, -.08)), 1.28, .16, LINE, .0045)               # noqa: F821
for k, a in enumerate((FACE - 36, FACE + 36), 1):          # a post at each end of the line, with a short rail back towards the door
    t = math.radians(a)
    f_ = m @ kit.RZ(a) @ T3(2.605)
    e_ = f_ @ T3(.95, 0)
    for c in (f_, e_):
        revolve(b, [(.085, 0), (.085, .010), (.078, .018), (.040, .026), (.026, .050), (.024, .90), (.032, .915), (.034, .965), (.028, .978), (0, .980)], [kit.DARK] * 4 + [kit.SHADE] + [kit.BRONZE] * 4, c, 40, closed=False)
        for j in range(4):
            kit.fastener(b, c @ kit.RZ(45 + 90 * j) @ T3(.060, 0, .0225), .007)
    for z in (.50, .86):
        sweep(b, [f_ @ Vector((.02, 0, z)), e_ @ Vector((-.02, 0, z))], .016 if z > .6 else .010, kit.EDGE if z > .6 else kit.BRONZE, 18)
    block(f"Collision_Line_{k}", f_ @ T3(.475, 0, .49), (1.05, .10, .98))

C = Vector((1.30, -2.80, 0))                     # the frame that looks through what people carry: they stand in it and face the record
m = Matrix.Translation(C)
kit.slab(b, m @ T3(0, 0, .0060), 1.30, 1.44, .010, kit.DARK, .06, edge=.003, back=False)
sweep(b, [m @ Vector((x, y, .0062)) for x, y in kit.flat_ring(1.18, 1.10, .05) + kit.flat_ring(1.18, 1.10, .05)[:1]], .0035, kit.BRONZE, 8, cap=False)
for s in (1, -1):                                # where the feet go
    foot = [(.046, -.11), (.050, -.04), (.044, .03), (.052, .09), (.040, .140), (0, .158), (-.036, .135), (-.046, .07), (-.038, .0), (-.044, -.08), (-.030, -.13), (.020, -.135)]
    at = flat_at(m @ T3(.05, s * .15, .0062) @ kit.RZ(90 + 7 * s))
    kit.field(b, at, [tuple(p[:2]) for p in smooth([Vector((x * s, y, 0)) for x, y in foot], 4, True)], kit.PEARL, .0012, (), .05)
    x = m @ T3(0, s * .63)
    rounded(b, x @ T3(0, 0, 1.09), (.36, .115, 2.14), kit.PEARL, .030, 5)
    rounded(b, x @ T3(0, 0, .09), (.42, .165, .18), kit.DARK, .020, 4)
    rounded(b, x @ T3(0, -s * .0585, 1.16), (.20, .010, 1.60), kit.TINT, .004, 2)
    rounded(b, x @ T3(0, -s * .0640, 1.16), (.030, .006, 1.52), kit.SIGNAL, .0025, 2)
    for z in (.42, 1.90):
        for u in (-.13, .13):
            kit.fastener(b, x @ facing((u, -s * .0585, z), -Y * s), .008)
    block(f"Collision_Search_{1 if s > 0 else 2}", x @ T3(0, 0, 1.08), (.40, .15, 2.16))
rounded(b, m @ T3(0, 0, 2.20), (.36, 1.38, .12), kit.PEARL, .030, 5)
rounded(b, m @ T3(-.1815, 0, 2.20), (.008, .40, .034), kit.FIELD, .003, 2)
block("Collision_Search_Top", m @ T3(0, 0, 2.20), (.36, 1.38, .12))
g = T3(C.x - 1.02, C.y)                          # the record: it turns its screen to both, so that whoever is searched can read it
rounded(b, g @ T3(0, 0, .012), (.34, .44, .024), kit.DARK, .010, 3)
rounded(b, g @ T3(0, 0, .52), (.11, .24, 1.00), kit.SHADE, .030, 5)
for s in (1, -1):
    q = g @ facing((s * .030, 0, 1.20), (s, 0, .45))
    rounded(b, q @ T3(0, 0, -.018), (.46, .255, .036), kit.PEARL, .012, 4)
    framed(b, flat_at(q @ T3(-.205, -.100, .0005)), .41, .20, 5, r=.012, rim=.006, high=.004, bend=1, mat=kit.BRONZE)     # noqa: F821
q = g @ facing((.085, 0, .96), (1, 0, .55))      # and a plate for the hand
rounded(b, q @ T3(0, 0, -.010), (.20, .20, .030), kit.SHADE, .010, 3)
framed(b, flat_at(q @ T3(-.080, -.080, .0055)), .16, .16, r=.016, rim=.006, high=.004, fill=kit.TINT, bend=1, mat=kit.BRONZE)     # noqa: F821
for s in (1, -1):
    for y in (-.17, .17):
        kit.fastener(b, g @ T3(s * .13, y, .0238), .009)
block("Collision_Record", g @ T3(0, 0, .65), (.34, .46, 1.30))
g = T3(C.x + 1.10, C.y - .02)                    # a tray for what is in people's pockets
rounded(b, g @ T3(0, 0, .012), (.30, .46, .024), kit.DARK, .010, 3)
rounded(b, g @ T3(0, 0, .44), (.10, .24, .86), kit.SHADE, .030, 5)
rounded(b, g @ T3(0, 0, .875), (.50, .92, .034), kit.PEARL, .014, 4)
for k, (y, mat) in enumerate(((-.22, kit.BLUE), (.22, kit.BLUE))):
    at = lambda x, y_, z, y=y: g @ Vector((x, y + y_, .893 + z))     # noqa: E731
    loft(b, [[at(x, y_, z) for x, y_ in kit.flat_ring(.40, .38, .05, e)] for e, z in ((-.030, .001), (0, .055), (.010, .058), (.010, .063), (-.004, .063), (-.034, .010))], mat, cap=False)
    kit.sheet(b, [tuple(at(x, y_, 0).xy) for x, y_ in kit.flat_ring(.40, .38, .05, -.033)], .9035, kit.SOFT, step=.3)
q = g @ facing((-.262, 0, .840), -X)
rounded(b, q @ T3(0, 0, .0), (.66, .100, .014), kit.SHADE, .004, 2)
engraved(b, flat_at(q @ T3(-.30, -.0375)), .60, .075, POCKETS, .0078)          # noqa: F821
block("Collision_Tray", g @ T3(0, 0, .46), (.52, .94, .94))

g = T3(2.25, .55) @ kit.RZ(-90)                  # the bench where somebody waits beside whoever brought them, in view of the watch
for s in (1, -1):
    c = g @ T3(s * .66)
    rounded(b, c @ T3(0, 0, .010), (.16, .44, .020), kit.DARK, .006)
    rounded(b, c @ T3(0, 0, .20), (.070, .26, .38), kit.SHADE, .018, 4)
    rounded(b, c @ T3(0, 0, .400), (.13, .42, .030), kit.SHADE, .010, 3)
    sweep(b, smooth([c @ Vector(v) for v in ((0, .17, .40), (0, .215, .55), (0, .235, .74), (0, .240, .90))], 5), .019, kit.SHADE, 18)
    for x in (-.055, .055):
        for y in (-.17, .17):
            kit.fastener(b, c @ T3(x, y, .0198), .010)
rounded(b, g @ T3(0, -.005, .428), (1.74, .46, .030), kit.PEARL, .013, 4)
for k in range(3):
    kit.cushion(b, g @ T3((k - 1) * .57, -.01, .442), .55, .43, .050, kit.CLOTH, .010, k + 41, 20, 16, .14, kit.BLUE)
rounded(b, g @ facing((0, .205, .665), (0, -1, .10)), (1.70, .20, .030), kit.EDGE, .013, 4)
sweep(b, smooth([g @ Vector(v) for v in ((-.84, .235, .84), (-.83, .240, .895), (-.76, .240, .910), (.76, .240, .910), (.83, .240, .895), (.84, .235, .84))], 5), .018, kit.BRONZE, 20)
rail_ = [g @ Vector(v) for v in ((-.80, -.205, .415), (-.80, -.275, .400), (-.74, -.290, .395), (.74, -.290, .395), (.80, -.275, .400), (.80, -.205, .415))]
sweep(b, smooth(rail_, 5), .012, kit.BRONZE, 16)           # and the rail that a wrist can be held to, if it has to be
c = g @ T3(.36, -.290, .372)
sweep(b, [c @ Vector((0, .026 * math.cos(a), .026 * math.sin(a))) for a in np.linspace(0, math.tau, 33)], .0045, kit.SHADE, 10, cap=False)
finish(b, "Reception")
block("Collision_Waiting", g @ T3(0, -.01, .24), (1.74, .50, .48))
block("Collision_Waiting_Back", g @ T3(0, .22, .68), (1.74, .08, .48))
kit.SEATS += [((g @ T3((k - 1) * .57, -.03, 0)).translation, -(g.to_3x3() @ Y), None) for k in (0, 2)]

# ================================================================ along the walls
b = bmesh.new()
kit.board(b, wall(-A, -.60, 1.72), "WATCH", 1.90)
m = wall(-A, 1.42, 1.28)                         # what people hand in when they come, under lock: they get all of it back
kit.slab(b, m @ T3(0, 0, .030), 1.00, 1.06, .034, kit.SHADE, .03, back=False)
for r in range(4):
    for c in range(3):
        q = m @ T3((c - 1) * .318, .375 - r * .250, .0305)
        kit.plate(b, flat_at(q @ T3(-.150, -.115)), .30, .23, kit.PEARL, .008, .014, pull=False)
        kit.stencil(b, q @ T3(-.070, .055, .0080), f"{r * 3 + c + 1:02d}", .060)
        kit.pull(b, q @ T3(0, -.040, .008), .13)
        rounded(b, q @ T3(.105, .055, .0085), (.020, .020, .004), kit.BRONZE if (r, c) != (0, 1) else kit.FIELD, .0015)
block("Collision_Belongings", T3(-A + .03, 1.42, 1.28), (.10, 1.0, 1.06))
for k, y in enumerate((-2.35, -2.955), 1):       # air and rescue, then fire
    kit.stores(b, S.at(-A, y), f"Collision_Locker_{k}", None, k == 2)
poster(b, wall(2.70, -B, 1.66), NOTICE, .80, 1.10)
kit.print_(b, wall(A, -3.35, 1.62), "DRILL", .60, .478)
kit.board(b, wall(TABLE.x, B, 1.70), "STATUS", .80)
m = wall(A, DOOR[1] + .96, 1.22)                 # the crank that opens the door without power
rounded(b, m @ T3(0, 0, .007), (.19, .44, .018), kit.PEARL, .006, 3)
kit.middle(b, m @ T3(0, .125, .016), .135, .105, "STATUS", r=.008, rim=.005, high=.004, mat=kit.BRONZE)
for k in range(2):
    kit.button(b, m @ T3(-.035 + .07 * k, .030, .016), .013, (kit.FIELD, kit.RED)[k])
revolve(b, [(.050, .015), (.050, .020), (.045, .024), (.030, .024), (.028, .019), (.014, .019), (.013, .034), (.010, .037), (0, .037)], [kit.BRONZE] * 3 + [kit.DARK] * 2 + [kit.BRONZE] * 3, m @ T3(0, -.100), 48, closed=False)
sweep(b, smooth([m @ Vector(q) for q in ((0, -.100, .034), (.020, -.092, .036), (.038, -.084, .036))], 4), .0055, kit.RED, 12)
revolve(b, [(.009, .030), (.010, .034), (.010, .056), (.007, .060), (0, .060)], kit.RED, m @ T3(.038, -.084), 24, closed=False)
m = wall(A, 1.15, 1.72)                          # three vests on their hooks, ready to put on
rounded(b, m @ T3(0, .03, .012), (1.56, .10, .026), kit.SHADE, .008, 3)


def vest(bm):
    """A protective vest as it hangs, its front towards the room (Z), its shoulders at the origin."""
    line = [(-.60, .185, .085), (-.56, .190, .092), (-.42, .186, .096), (-.28, .184, .104), (-.18, .172, .104), (-.12, .168, .096), (-.05, .170, .080), (-.01, .150, .055)]
    fine = [Vector(q) for q in smooth([Vector(q) for q in line], 4)]
    loops = [[Vector((q.y * math.copysign(abs(math.cos(a)) ** .75, math.cos(a)), q.x - (.050 * (1 - min(1, abs(math.cos(a)) / .55)) ** .6 if i > len(fine) - 7 else 0), .105 + q.z * math.sin(a) + .004 * math.sin(6 * a + q.x * 15))) for a in np.linspace(0, math.tau, 56, endpoint=False)] for i, q in enumerate(fine)]
    loft(bm, loops, kit.BLUE)
    for x, y, w, h_, mat in ((0, -.215, .245, .235, "PEARL"), (0, -.400, .285, .095, "PEARL"), (0, -.515, .285, .095, "PEARL")):
        rounded(bm, T3(x, y, .208) @ Matrix.Rotation(-.02, 4, "X"), (w, h_, .024), getattr(kit, mat), .011, 4)
    rounded(bm, T3(0, -.150, .2215), (.110, .026, .006), kit.BRONZE, .002, 2)
    rounded(bm, T3(.075, -.255, .2215), (.060, .060, .006), kit.FIELD, .0025, 2)
    for s in (1, -1):
        for y in (-.40, -.515):
            rounded(bm, T3(s * .178, y, .165) @ Matrix.Rotation(s * .95, 4, "Y"), (.075, .046, .010), kit.DARK, .004, 2)
            rounded(bm, T3(s * .158, y, .192) @ Matrix.Rotation(s * .75, 4, "Y"), (.026, .054, .012), kit.BRONZE, .004, 2)
        rounded(bm, T3(s * .105, -.030, .125), (.066, .060, .13), kit.DARK, .018, 4)
    sweep(bm, smooth([Vector(q) for q in ((-.045, -.035, .055), (-.030, .030, .055), (.030, .030, .055), (.045, -.035, .055))], 5), .007, kit.DARK, 12)


vest_ = kit.again("Vest", vest)
for j in range(3):
    q = m @ T3((j - 1) * .52)
    sweep(b, smooth([q @ Vector(v) for v in ((0, .035, .020), (0, .030, .080), (0, .040, .105), (0, .065, .112))], 5), .0085, kit.BRONZE, 14)
    kit.place(f"Vest_{j + 1:02d}", vest_, q)
block("Collision_Vests", T3(A - .11, 1.15, 1.42), (.22, 1.50, .72))
S.handrail(b, [(-A, .30, 3.30), (-A, -2.65, 1.20), (MID, -B, W + .1), (A, 1.15, 1.60), (A, -3.35, .2), (-3.25, B, 2.8), (-.45, B, 2.8), (-1.85, B, .6), (.90, B, .5), (-A, FRONT, .6), (-A, 3.5, .1)])
for x, y, w in ((A, -.18, .36), (A, 2.55, .40), (1.45, -B, .40), (-A, -1.75, .40), (1.95, B, .40), (3.75, B, .40)):                   # battery lamps low on the walls
    kit.battery(b, wall(x, y, .30) @ T3(0, 0, .012), w, .055)
for x in (-1.95, .80):                           # and one in the foot of each post, for the way past the cells
    kit.battery(b, facing((x - .02, FRONT - .066, .30), -Y), .11, .050)
finish(b, "Fittings")
kit.bench(S.at(2.70, -B), 1.50)
b = bmesh.new()
spots = []
for x, y, to, w in ((3.30, -1.35, (3.7, -1.35, 0), 30), (-2.1, -.75, (-2.2, -.65, .8), 40), (-3.2, 1.10, (-3.5, 2.2, 1.0), 30), (-.5, 1.10, (-.3, 2.2, 1.0), 30), (-3.0, -2.95, (-3.0, -4.3, 1.2), 30),
                    (-.9, -2.95, (-.9, -4.3, 1.2), 30), (2.70, -3.2, (2.7, -4.6, 1.5), 26), (3.3, 1.1, (A, 1.15, 1.3), 24), (2.85, 3.15, (2.85, 3.3, .7), 46), (.85, -2.1, (1.0, -2.8, 1.0), 34), (1.55, .55, (2.1, .55, .5), 24)):
    kit.downlight(b, T3(x, y, H - .02) @ Matrix.Rotation(math.pi, 4, "X"))
    spots.append((Vector((x, y, H - .024)), Vector(to), w))
finish(b, "Downlights")

empty("Stand_01", tuple(K + f * 2.80), -f)                                     # whoever reports to the watch, behind the line
empty("Stand_02", (-3.45, 1.55, 0), (0, 1, 0))                                 # at the glass of the first cell
empty("Stand_03", (-1.9, -3.30, 0), (0, -1, 0))
empty("Stand_04", (2.6, 1.2, 0), (-1, .1, 0))
empty("Stand_05", C, (-1, 0, 0))                                               # whoever is searched
empty("Interact_04", C + Vector((-1.45, 0, 0)), (1, 0, 0))                     # and whoever records it
empty("Interact_01", AT, f)
empty("Interact_02", (-1.9, -3.30, 0), (0, -1, 0))
empty("Interact_03", (-3.75, 1.42, 0), (-1, 0, 0))
empty("Entry_01", (A - .6, DOOR[1], 0), (-1, 0, 0))
empty("Ship_Origin", -SHIP_AT, (0, -1, 0))
kit.tidy(root)
solid_room.close(root, also=[(x, y, z) for x in (-3.8, -2.4, -1.0, .2, 1.8, 3.6) for y in (-3.5, -1.8, 1.2, 3.1) for z in (.5, 1.1, 1.7)] + [(-1.9, -4.35, z) for z in (.6, 1.2)])

# ================================================================ lamps
battery = dict(color=(.70, .84, 1), normal="off", alert="off", power_loss="on")
WHITE, CEILING, STRIP = (1, .95, .89), 2.2, 125  # watts for a square meter of ceiling and of light strip, nearly as in the hallways
kit.ceiling(lamps, "Room_Walls", "Ceiling", S, CEILING)
kit.strips(lamps, "Room_Walls", "Ceiling", "Cabin light", STRIP, 10.5, shell=S, color=WHITE, alert="dim")
kit.strips(lamps, "Room_Walls", "Cove", "Signal light", 24, 10, color=(.45, .65, 1), alert="red")
for p, to, w in spots:
    d = (to - p).normalized()
    lamps.add("Work", room_lamps.Patch(*(np.array(v) for v in ([p], [d], [.011])), "Downlights/Cabin light"), w, color=WHITE, shape="disc", toward=d, sizes=(.12, .12), cone=72)
for k in (1, 2):                                 # nobody is left in the dark behind a locked door
    glow = room_lamps.glowing(f"Cell_{k:02d}_Room", "Cabin light")
    lamps.add("Cell", max(glow, key=lambda p: p.middle[2]), 34, color=WHITE, shape="panel", toward=-Z, sizes=(.20, 1.10), power_loss="dim")
    lamps.add("Reading", min(glow, key=lambda p: p.middle[2]), 7, color=(1, .90, .76), toward=(0, -.35, -1), sizes=(.03, 1.10), power_loss="same")
lamps.add("Cabinet", room_lamps.glowing("Cabinet", "Cabin light"), 4 * 9, color=WHITE, toward=F.to_3x3() @ Vector((0, .55, -1)), power_loss="dim")
lamps.add("State", [p for p in room_lamps.glowing("Cells", "Signal light")], 3, color=(.45, .65, 1), alert="red")
lamps.add("Search", room_lamps.glowing("Reception", "Signal light"), 2 * 4, color=(.45, .65, 1), toward=lambda p: p.normal, alert="same")
lamps.add("Console", room_lamps.joined(room_lamps.glowing("Console_Watch", "Display Security")), 4, color=(.42, .62, 1), shape="panel", toward=-f + Z, sizes=(.35, 1.5), power_loss="dim")
lamps.add("Boards", [p for p in room_lamps.glowing("Fittings", "Displays") if p.area > .3], 7, color=(.42, .62, 1), shape="panel")
lamps.add("Emergency", room_lamps.glowing("Fittings", "Emergency light"), 8 * 24, toward=lambda p: (p.normal[0], p.normal[1], -.15), **battery)
kit.seats()
lamps.report()
kit.export(root, os.path.join(OUT, "common_resolve_security.glb"))
