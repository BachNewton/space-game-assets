"""Builds what a trader needs at any station: a counter and a price board.

    python make.py market [counter price_board]
"""
import os
import sys

ALL = ["counter", "price_board"]
if "--list" in sys.argv:
    sys.exit(print(*ALL))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402
from goods_a import BRASS, steel, rubber  # noqa: E402
from kit import *  # noqa: E402,F403

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = ""


def counter():
    """2.2 m wide. The customer stands in front (-Y), the trader behind. A scale is let into the top, and the shutter closes over the trader's side."""
    Asset("counter", OUT, 4096, .55, .30, 61)
    top_, body_ = mat("metal", (.36, .36, .355), rough=.34, tarnish=.35, brush="x"), mat("paint", (.145, .155, .165), rough=.46, chip=3)
    dk, s, pan = mat("cast", (.036, .038, .042), rough=.52), steel(), mat("paint", (.25, .26, .265), rough=.44, chip=2.6)
    wood = mat("wood", (.155, .090, .050), axis="x", ring=6, rough=.42)
    b = Part("Body")
    W, D_, H = 2.20, .78, 1.02
    b.box((W - .10, D_ - .16, .10), (0, .01, .050), dk, .004, 2)        # plinth, set back for feet
    b.box((W, .034, H - .165), (0, -D_ / 2 + .055, .10 + (H - .165) / 2), body_, .006, 3)
    for sx in (-1, 1):
        b.box((.040, D_ - .11, H - .165), (sx * (W / 2 - .020), .010, .10 + (H - .165) / 2), body_, .008, 3)
        b.box((.052, .052, H - .165), (sx * (W / 2 - .026), -D_ / 2 + .061, .10 + (H - .165) / 2), dk, .008, 3)
    for k in range(4):                                                 # front panels on a frame
        x = (k - 1.5) * .512
        b.box((.492, .014, .62), (x, -D_ / 2 + .034, .545), pan, .005, 3)
        for sx in (-1, 1):
            for sz in (-1, 1):
                b.bolt((x + sx * .222, -D_ / 2 + .027, .545 + sz * .286), -Y, .0055, s, "round", .004)
    b.cyl((-W / 2 + .12, -D_ / 2 - .005, .215), (W / 2 - .12, -D_ / 2 - .005, .215), .019, s, seg=28)     # foot rail
    for x in (-.86, 0, .86):
        b.tube(curve([(x, -D_ / 2 + .030, .285), (x, -D_ / 2 - .004, .275), (x, -D_ / 2 - .005, .215)], 5), .012, s, 14)
        b.cyl((x, -D_ / 2 + .030, .285), (x, -D_ / 2 + .018, .285), .028, s, seg=24)
    sx0, sy0, sw, sd = .62, -.02, .46, .40                             # the scale's well
    zt = H - .002
    b.slab([(x, y - .005) for x, y in rounded(W + .03, D_ + .02, .022, 6)], [[(sx0 + x, sy0 + y) for x, y in rounded(sw + .012, sd + .012, .016, 5)]], .030, top_, .024, at=(0, 0, zt - .030))
    b.box((W - .01, D_ - .03, .022), (0, 0, zt - .041), dk, .003, 2)
    b.box((W - .10, .050, .020), (0, -D_ / 2 - .018, zt - .012), wood, .007, 3)     # edge that hands wear smooth
    mat_ = rubber((.030, .031, .034))
    b.box((.70, .46, .005), (-.38, -.03, zt + .0023), mat_, .002, 2)   # where goods are laid out
    pl = Part("Scale", at=(sx0, sy0, zt))
    pl.box((sw, sd, .012), (0, 0, -.004), s, .004, 3)
    for k in range(5):
        pl.box((sw - .05, .004, .0008), (0, (k - 2) * .07, .0021), dk, 0)
    m = T(sx0, .285, zt)                                   # two readouts of one weight: each side sees the same
    b.box((.050, .040, .050), m @ T(0, 0, .022), dk, .004, 2)
    b.box((.300, .050, .120), m @ T(0, 0, .105), dk, .010, 3)
    sc = mat("screen", (.006, .008, .010), rough=.14, label="Screen_01")
    sc2 = mat("screen", (.006, .0081, .010), rough=.14, label="Screen_02")
    for y, k, n in ((-.0256, sc, 1), (.0256, sc2, -1)):
        q = [(-.130 * n, y, .058), (.130 * n, y, .058), (.130 * n, y, .152), (-.130 * n, y, .152)]
        b.faces(q, [(0, 1, 2, 3)], k, m)
    # trader's side: shelf, drawers, a strong box
    b.box((W - .08, D_ - .17, .020), (0, .035, .46), dk, .003, 2)
    b.box((.020, D_ - .17, H - .17), (-.30, .035, .535), dk, .002, 1)
    b.box((.020, D_ - .17, H - .17), (.42, .035, .535), dk, .002, 1)
    for k in range(3):
        b.box((.68, .018, .150), (.06, D_ / 2 - .050, .545 + k * .160), pan, .004, 2)
        b.handle((-.03, D_ / 2 - .041, .585 + k * .160), (.15, D_ / 2 - .041, .585 + k * .160), .026, .0055, s, None, (0, 1, 0))
        b.cyl((.34, D_ / 2 - .043, .585 + k * .160), (.34, D_ / 2 - .036, .585 + k * .160), .011, s)
    b.box((.58, .46, .40), (.745, .06, .275), dk, .008, 3)
    b.box((.52, .030, .34), (.745, .300, .275), body_, .006, 3)
    b.cyl((.90, .312, .275), (.90, .345, .275), .034, s, seg=40)
    for k in range(3):
        a = TAU * k / 3
        b.cyl((.90, .338, .275), (.90 + .062 * math.cos(a), .338, .275 + .062 * math.sin(a)), .0055, s)
    for z in (.17, .38):
        b.cyl((.50, .312, z - .03), (.50, .312, z + .03), .011, s)
    lamp = mat("light", (1.0, .88, .72), glow=2.5, label="Light_Counter")
    b.box((W - .30, .012, .008), (0, -D_ / 2 + .048, H - .060), lamp, .002, 1)     # under the edge
    b.box((W - .28, .020, .014), (0, -D_ / 2 + .050, H - .050), dk, .003, 1)
    decal(b, "label:none:12:pale", (.745, .315, .375), Y, Z, .12, .066, .01, worn=.5)
    decal(b, "frame:faint", (-.38, -.03, zt + .0048), Z, Y, .66, .42, .003, worn=.6)
    clip("Weigh", pl, "location", [(0, (sx0, sy0, zt)), (.25, (sx0, sy0, zt - .0025)), (.5, (sx0, sy0, zt - .0016)), (.8, (sx0, sy0, zt - .002))])
    collide((W, D_, H), (0, 0, H / 2))
    collide((.30, .05, .15), (sx0, .285, zt + .085))
    mark("Interact_01", (0, -D_ / 2, 1.0), -Y)
    mark("Interact_02", (0, D_ / 2, 1.0), Y)
    mark("Goods_01", (-.38, -.03, zt + .005))
    mark("Goods_02", (0, 0, .003), parent=pl)
    return [(b, "Screen_01"), (b, "Screen_02")]


def price_board():
    """Free-standing, 2.15 m high, with a blank screen of 1.5 x 0.85 m that leans a little toward who reads it."""
    Asset("price_board", OUT, 4096, .50, .30, 63)
    dk, s = mat("cast", (.036, .038, .042), rough=.50), steel()
    sh, pan = mat("paint", (.145, .155, .165), rough=.44, chip=3), mat("paint", (.25, .26, .265), rough=.44, chip=2.6)
    b = Part("Body")
    w, h = 1.50, .85
    b.loft([[(x, y, z) for x, y in rounded(1.06 - q, .56 - q, .06, 6)] for z, q in ((0, .02), (.012, 0), (.040, 0), (.060, .05), (.066, .10))], dk)
    for x in (-.30, .30):
        b.loft([[(px_ + x, y + .03, z) for px_, y in rounded(.085 - q, .055 - q * .5, .014, 4)] for z, q in ((.060, .0), (1.90, .012))], sh)
        b.box((.13, .11, .030), (x, .03, .075), dk, .006, 3)
        for sx in (-1, 1):
            for y in (-.010, .070):
                b.bolt((x + sx * .052, y, .090), Z, .008, s)
    b.cyl((-.28, .03, .52), (.28, .03, .52), .016, s, seg=28)
    b.box((.34, .050, .24), (0, .030, .72), dk, .008, 3)               # power and data
    for k in range(6):
        b.box((.26, .004, .007), (0, .003, .645 + k * .020), s, .001, 1)
    b.tube(curve([(.12, .05, .82), (.13, .07, .95), (.10, .085, 1.10), (.08, .08, 1.20)], 6), .010, rubber(), 12)
    tilt = T(0, -.030, 1.655) @ R(6, "X") @ R(90, "X")                 # X right, Y up, Z to the reader
    b.loft([[(x, y, z) for x, y in rounded(w + .09 - q, h + .09 - q, .035, 6)] for z, q in ((-.040, .10), (-.030, .03), (-.010, .0), (.016, .0), (.022, .012))], sh, at=tilt)
    b.slab(rounded(w + .066, h + .066, .028, 6), [rounded(w, h, .006, 3)], .010, dk, .007, at=tilt @ T(0, 0, .0205))
    sc = mat("screen", (.006, .008, .010), rough=.12, label="Screen_01")
    b.faces([(-w / 2, -h / 2, .0245), (w / 2, -h / 2, .0245), (w / 2, h / 2, .0245), (-w / 2, h / 2, .0245)], [(0, 1, 2, 3)], sc, tilt)
    b.box((w * .72, h * .62, .030), tilt @ T(0, 0, -.052), pan, .008, 3)
    for k in range(9):
        b.box((w * .58, .008, .006), tilt @ T(0, -.16 + k * .040, -.068), dk, .002, 1)
    for x in (-.30, .30):
        b.box((.10, .34, .030), tilt @ T(x, -.02, -.075), dk, .006, 3)
    b.box((w + .07, .085, .016), tilt @ T(0, h / 2 + .056, .050), sh, .006, 3)     # a hood against glare, with a lamp that says open or closed
    b.box((w + .04, .012, .008), tilt @ T(0, h / 2 + .0395, .012 + .034), mat("light", (.95, .90, .80), glow=2.0, label="Light_Board"), .002, 1)
    for x in (-1, 1):
        b.box((.030, .05, .050), tilt @ T(x * (w / 2 + .010), h / 2 + .045, .030), dk, .005, 2)
    b.cyl(tilt @ Vector((w / 2 - .01, -h / 2 - .020, .026)), tilt @ Vector((w / 2 - .01, -h / 2 - .020, .0345)), .009, s, seg=28)
    decal(b, "label:none:16:pale", (0, .0555, .78), Y, Z, .13, .07, .01, worn=.5)
    collide((1.06, .56, .065), (0, 0, .0325))
    for x in (-.30, .30):
        collide((.10, .07, 1.2), (x, .03, .66))
    bpy.context.view_layer.update()
    hull([tilt @ Vector((x, y, z)) for x in (-w / 2 - .045, w / 2 + .045) for y in (-h / 2 - .045, h / 2 + .07) for z in (-.07, .05)])
    mark("Interact_01", (0, -.55, 1.2), -Y)
    return [(b, "Screen_01")]


def make(n):
    global OUT
    OUT = os.path.join(HERE, "market", n + ".glb")
    kit.finish(globals()[n]())


if __name__ == "__main__":
    kit.build([a for a in sys.argv if a in ALL] or ALL, make)
