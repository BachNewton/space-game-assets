"""Builds the tags that hang on containers and say three things: whose it is, what is in it, how to treat it.

    python make.py tags [human_tag ...]

Each people makes its own, and there is a plain one. All have the same size and the same three fields in the same order, left to right, each a material of its own
with coordinates from 0 to 1: Field_Owner, Field_Contents, Field_Handling. A tag hangs on a marker Tag_01: its origin lies on the surface, in the middle of its back.
"""
import os
import sys

WHO = "human marowen oshene selvane brannoc pellin ombrey hallin stelk amarit lorune kesh joined".split()
ALL = [f"{w}_tag" for w in WHO] + ["plain_tag"]
if "--list" in sys.argv:
    sys.exit(print(*ALL))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit  # noqa: E402
from cultures import CULTURES as C  # noqa: E402
from goods_a import BRASS, steel, rubber  # noqa: E402
from kit import *  # noqa: E402,F403

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("TAGS_OUT") or os.path.join(HERE, "tags")
F, STEP = .070, .0765                                                  # side of a field, and from one to the next
W, H = .242, .084                                                      # the plate
EXAMPLE = dict(human=("human", "translator", "dry"), marowen=("marowen", "grain", "dry"), oshene=("oshene", "reference_clock", "fragile"), selvane=(None, "cipher_key", "dry"), brannoc=("brannoc", "oath_iron", "upright"),
               pellin=("pellin", "bottled_fuel", "blast"), ombrey=("ombrey", "fever_medicine", "cold"), hallin=("hallin", "medical_kit", "dry"), stelk=("stelk", "uranium", "radiation"), amarit=("amarit", "seed_stock", "alive"),
               lorune=("lorune", "manuscript", "fragile"), kesh=("kesh", "ration", "cold"), joined=(None, "still_band", "poison"), plain=("human", "iron", "upright"))
BLANK = (.72, .69, .60)                                                # an empty card


def fields(p, z, owner=BLANK, size=F, shut=None):
    """Three cards, flat at height z. The owner's card keeps the color of the plate where a people names no owner, and lies at height `shut`."""
    z_ = z
    for k, (name, c) in enumerate((("Field_Owner", owner), ("Field_Contents", BLANK), ("Field_Handling", BLANK))):
        x, h = (k - 1) * STEP, size / 2
        z = shut if shut and not k else z_
        p.faces([(x - h, -h, z), (x + h, -h, z), (x + h, h, z), (x - h, h, z)], [(0, 1, 2, 3)], mat("screen", tuple(v + k * 1e-4 for v in c), rough=.62, label=name))


def windows(r=.003, size=F):
    return [[(x + (k - 1) * STEP, y) for x, y in rounded(size, size, r, 3)] for k in range(3)]


def human(p):
    """Pressed and painted plate with windows. Cards slide in from behind, two quarter-turn screws hold the plate."""
    c = C["human"]
    blue, al, s = mat("paint", c["second"], rough=.40, chip=1.0), mat("metal", (.56, .57, .58), rough=.38, brush="x"), steel()
    p.prism(rounded(W, H, .006, 5), .0014, al, bevel=.0004)
    p.slab(rounded(W, H, .006, 5), windows(), .0022, blue, at=T(0, 0, .0013))
    fields(p, .0021, size=F + .0012)
    for x in (-1, 1):                                                  # ears with the screws
        p.slab(rounded(.030, .016, .007, 6), [ngon(20, .0042)], .0026, al, at=T(x * .084, H / 2 + .0062, 0))
        p.lathe([(.0060, .0026), (.0060, .0036), (.0052, .0042), (0, .0042)], s, T(x * .084, H / 2 + .0070, 0), 28)
        p.box((.0084, .0012, .0006), T(x * .084, H / 2 + .0070, .0043) @ R(25 * x, "Z"), rubber(), 0)


def brannoc(p):
    """A forged iron plate that hangs by two links from hooks. Claws are hammered down over each card."""
    iron, brass = mat("cast", (.060, .053, .048), rough=.55), mat("metal", C["brannoc"]["accent"], rough=.36, tarnish=.6)
    dark = mat("metal", (.10, .095, .09), rough=.42, hammer=.007, dent=.10, tarnish=.5)
    r = random.Random(4)
    o = [(x + r.uniform(-.0006, .0006), y + r.uniform(-.0006, .0006)) for x, y in [(-W / 2, -H / 2 + .007), (-W / 2 + .007, -H / 2), (W / 2 - .007, -H / 2), (W / 2, -H / 2 + .007), (W / 2, H / 2 - .007), (W / 2 - .007, H / 2), (-W / 2 + .007, H / 2), (-W / 2, H / 2 - .007)]]
    p.prism(o, .0030, dark, T(0, 0, .0004), .0009, 2)
    fields(p, .0037)
    for k in range(3):                                                 # each card on a low seat, four claws over its corners
        x = (k - 1) * STEP
        p.box((F + .0006, F + .0006, .0006), (x, 0, .0032), iron, 0)
        for a in (-1, 1):
            for b in (-1, 1):
                p.prism([(0, 0), (.0115, .0012), (.0100, .0040), (.0040, .0100), (.0012, .0115)], .0013, iron, T(x + a * (F / 2 + .0016), b * (F / 2 + .0016), .0038) @ Matrix.Diagonal((-a, -b, 1, 1)), .0003, 1)
    for x in (-1, 1):
        u = x * .078
        p.slab(rounded(.018, .014, .006, 5), [ngon(18, .0030)], .0028, dark, at=T(u, H / 2 + .0040, .0005))
        ring = [(u + .0052 * math.sin(t) * .8, H / 2 + .0105 + .0070 * math.cos(t), .0019 + .0011 * math.cos(t)) for t in [TAU * i / 28 for i in range(28)]]
        p.tube(ring, .0011, iron, 8, closed=True)
        p.box((.016, .012, .0018), (u, H / 2 + .0205, .0009), iron, .0005, 1)
        p.tube(curve([(u, H / 2 + .0190, .0012), (u, H / 2 + .0178, .0040), (u, H / 2 + .0155, .0046), (u, H / 2 + .0138, .0036)], 4), .0013, iron, 8)
        for q in (-1, 1):
            p.bolt((u + q * .0052, H / 2 + .0222, .0018), Z, .0017, brass, "rivet", .0010)


def selvane(p):
    """A dark folded sheath, held by a cord that runs through it. Two cards show. Where others name the owner it stays shut, and that is meant."""
    c = C["selvane"]
    skin, edge, cord = mat("leather", tuple(v * .6 for v in c["second"]), rough=.46), mat("plastic", c["hull"], rough=.34), mat("cloth", (.16, .035, .11), thread=.35, shine=.8)
    silver = mat("metal", c["accent"], rough=.30)
    p.prism(rounded(W, H, .010, 7), .0016, edge, bevel=.0005)
    p.slab(rounded(W - .002, H - .002, .009, 7), windows(.006, F - .0015), .0020, skin, at=T(0, 0, .0016))
    fields(p, .0021, owner=(.030, .011, .026))
    x = -STEP                                                          # the shut field: two flaps laid over each other on the slant
    d = F / 2 - .0028
    for q in (1, -1):                                                  # the upper one overlaps the lower
        o = [(-d, -.004), (d, .010), (d, d), (-d, d)] if q > 0 else [(-d, -d), (d, -d), (d, .0125), (-d, -.0015)]
        p.prism(o, .0008, skin, T(x, 0, .0024 if q < 0 else .0034), .0003, 2)
    for s in (-1, 1):
        u = s * .058
        p.slab(ngon(24, .0052), [ngon(20, .0032)], .0012, silver, at=T(u, H / 2 + .0052, .0002))
    p.tube(curve([(-.058, H / 2 + .0050, .0006), (-.046, H / 2 + .0120, .0030), (-.018, H / 2 + .0165, .0026), (0, H / 2 + .0172, .0026), (.018, H / 2 + .0165, .0026), (.046, H / 2 + .0120, .0030), (.058, H / 2 + .0050, .0006)], 8), .0014, cord, 10)
    p.lathe([(.0060, 0), (.0060, .0030), (.0050, .0044), (0, .0046)], silver, T(0, H / 2 + .0172, 0), 28)


def marowen(p):
    """A thin board of varnished wood on a loop of rope. Cards sit under copper corners."""
    wood, cop, rope = mat("wood", (.34, .20, .095), axis="x", ring=3, rough=.42), mat("metal", (.50, .30, .16), rough=.36, tarnish=.8), mat("cloth", (.47, .36, .20), thread=.5, fuzz=.8)
    p.slab(rounded(W, H, .008, 5), windows(), .0040, wood, .0012, at=T(0, 0, .0002))
    fields(p, .0033)
    for k in range(3):
        for a in (-1, 1):
            for b in (-1, 1):
                p.prism([(0, 0), (.0110, 0), (0, .0110)], .0007, cop, T((k - 1) * STEP + a * (F / 2 + .0022), b * (F / 2 + .0022), .00425) @ Matrix.Diagonal((-a, -b, 1, 1)), .0002, 1)
    for x in (-1, 1):
        p.lathe([(.0034, .0042), (.0052, .0042), (.0052, .0049), (.0034, .0049), (.0034, .0042)], cop, T(x * .032, H / 2 - .0030, 0), 22)
    p.tube(curve([(-.032, H / 2 - .0030, .0052), (-.030, H / 2 + .0040, .0050), (-.014, H / 2 + .0150, .0030), (0, H / 2 + .0195, .0028), (.014, H / 2 + .0150, .0030), (.030, H / 2 + .0040, .0050), (.032, H / 2 - .0030, .0052)], 8), .0017, rope, 10)
    for x in (-1, 1):
        p.lathe([(0, .0044), (.0030, .0048), (.0036, .0066), (.0024, .0082), (0, .0086)], rope, T(x * .032, H / 2 - .0030, 0), 14)
    p.lathe([(.0048, 0), (.0048, .0042), (.0066, .0050), (.0066, .0058), (.0052, .0064), (0, .0066)], cop, T(0, H / 2 + .0165, 0), 26)


def oshene(p):
    """One black plate without a screw to be seen. Thin inlaid lines of brass measure out the three fields."""
    c = C["oshene"]
    black, gold = mat("paint", c["hull"], rough=.22, chip=.3), mat("metal", (.78, .62, .36), rough=.30, tarnish=.05)
    p.slab(rounded(W, H + .010, .0015, 2), windows(.0004), .0034, black, .0010, at=T(0, .003, .0002))
    fields(p, .0030)
    for k in range(3):
        x = (k - 1) * STEP
        o, i = rounded(F + .0044, F + .0044, .0006, 2), rounded(F + .0020, F + .0020, .0004, 2)
        p.slab([(x + u, v) for u, v in o], [[(x + u, v) for u, v in i]], .00025, gold, at=T(0, 0, .0037))
    p.box((W - .012, .0012, .0003), (0, H / 2 + .0045, .0038), gold, 0)


def pellin(p):
    """A square of hull plate with the edge still bent, hung from wire. Each card is kept by whatever was at hand: a strip, a clip, two screws."""
    c = C["pellin"]
    teal, red, s = mat("paint", c["hull"], rough=.52, chip=.8, rust=.35), mat("paint", c["second"], rough=.5, chip=.8, rust=.3), steel()
    r = random.Random(9)
    o = [(-W / 2, -H / 2 + .002), (-.04, -H / 2 - .001), (.05, -H / 2 + .0008), (W / 2 - .008, -H / 2), (W / 2, -H / 2 + .009), (W / 2 - .001, H / 2), (.03, H / 2 + .0015), (-W / 2 + .003, H / 2 - .0005)]
    p.prism(o, .0022, teal, T(0, 0, .0002), .0004, 1)
    for k, a in enumerate((-1.4, .8, -.6)):                            # backing pieces from other plates, not quite straight
        p.box((F + .0030, F + .0030, .0006), T((k - 1) * STEP, 0, .0026) @ R(a, "Z"), (s, red, s)[k], .0002, 1)
    fields(p, .0033, size=F - .0012)
    for k, x in enumerate((-STEP, 0, STEP)):
        for y in (-1, 1):
            if k == 1:
                p.box((.014, .0070, .0010), T(x + y * .012, y * (F / 2 + .0008), .0039), s, .0004, 1)
            else:
                p.box((.050, .0042, .0009), T(x, y * (F / 2 - .0002), .0040) @ R(r.uniform(-1, 1), "Z"), (red, teal)[k == 2], .0003, 1)
                for q in (-1, 1):
                    p.bolt((x + q * .021, y * (F / 2 - .0002), .0044), Z, .0017, s, "round", .0011)
    for x in (-.072, .068):
        p.tube([(x + .0042 * math.cos(t) * (1 + .12 * math.sin(3 * t)), H / 2 + .0060 + .0105 * math.sin(t), .0036 + .0022 * math.sin(t + 2)) for t in [TAU * i / 30 for i in range(30)]], .0007, s, 7, closed=True)
        p.tube([(x + .0036 * math.cos(t), H / 2 + .0070 + .0100 * math.sin(t), .0030 + .0018 * math.sin(t + 3)) for t in [TAU * i / 30 for i in range(30)]], .0007, s, 7, closed=True)
        p.box((.010, .012, .0016), (x, H / 2 + .0185, .0008), s, .0005, 1)
        p.bolt((x, H / 2 + .0200, .0016), Z, .0024, s, "hex", .0016)


def ombrey(p):
    """Red leather in a gilded frame, closed by a seal. It looks like the cover of a contract, because it is one."""
    c = C["ombrey"]
    red, gold = mat("leather", c["hull"], rough=.38), mat("metal", (.80, .54, .20), rough=.30, tarnish=.05)
    p.slab(rounded(W - .004, H - .002, .004, 4), windows(.0015), .0030, red, .0008, at=T(0, 0, .0004))
    fields(p, .0029)
    p.slab(rounded(W, H + .002, .005, 5), [rounded(W - .0080, H - .0060, .0030, 4)], .0042, gold)
    for k in range(3):
        x = (k - 1) * STEP
        p.slab([(x + u, v) for u, v in rounded(F + .0036, F + .0036, .0022, 3)], [[(x + u, v) for u, v in rounded(F + .0012, F + .0012, .0014, 3)]], .0007, gold, at=T(0, 0, .0034))
    p.slab(rounded(.060, .016, .0075, 8), [rounded(.046, .0052, .0024, 4)], .0028, gold, at=T(0, H / 2 + .0085, .0002))
    p.box((.040, .020, .0012), (0, H / 2 + .0105, .0034), red, .0004, 1)
    p.lathe([(.0095, .0040), (.0100, .0046), (.0096, .0056), (.0080, .0060), (.0074, .0053), (0, .0053)], mat("glaze", (.24, .012, .020), rough=.30, chip=0), T(0, H / 2 + .0105, 0), 30)


def hallin(p):
    """White plate with a red edge and a wide loop, made to be read and taken off by somebody in mittens."""
    c = C["hallin"]
    white, red, cord = mat("plastic", c["hull"], rough=.40), mat("plastic", c["accent"], rough=.42), mat("cloth", c["accent"], thread=.5, fuzz=.3)
    cut = lambda w, h, q: [(-w / 2 + q, -h / 2), (w / 2 - q, -h / 2), (w / 2, -h / 2 + q), (w / 2, h / 2 - q), (w / 2 - q, h / 2), (-w / 2 + q, h / 2), (-w / 2, h / 2 - q), (-w / 2, -h / 2 + q)]     # noqa: E731
    p.slab(cut(W - .003, H - .003, .0070), windows(.004), .0034, white, .0010, at=T(0, 0, .0004))
    fields(p, .0031)
    p.slab(cut(W, H, .0080), [cut(W - .0034, H - .0034, .0068)], .0046, red)
    for x in (-1, 1):
        p.slab(ngon(6, .0078), [ngon(18, .0036)], .0030, red, at=T(x * .050, H / 2 + .0030, .0003))
    p.tube(curve([(-.050, H / 2 + .0028, .0030), (-.045, H / 2 + .0120, .0040), (-.020, H / 2 + .0200, .0030), (.020, H / 2 + .0200, .0030), (.045, H / 2 + .0120, .0040), (.050, H / 2 + .0028, .0030)], 8), .0021, cord, 10)
    p.prism(ngon(6, .0080), .0054, white, T(0, H / 2 + .0200, .0002), .0008, 2)


def stelk(p):
    """Stamped sheet from a press, one of ten thousand. Tabs are bent over the cards, and a lead seal proves that an office has looked."""
    c = C["stelk"]
    grey, olive, lead = mat("metal", c["hull"], rough=.50, tarnish=.5), mat("paint", c["second"], rough=.55, chip=.35), mat("metal", (.20, .205, .215), rough=.55, tarnish=.6)
    p.slab(rounded(W, H, .0008, 1), windows(.0005), .0026, olive, .0007, at=T(0, 0, .0003))
    fields(p, .0025)
    for k in range(3):
        for a in (-1, 1):
            p.box((.016, .0052, .0007), (k * STEP - STEP, a * (F / 2 + .0004), .0034), grey, .0002, 1)
            p.box((.0052, .016, .0007), (k * STEP - STEP + a * (F / 2 + .0002), 0, .0034), grey, .0002, 1) if k != 1 else None
    for x in (-1, 1):                                                  # the strip it slides onto
        p.slab(rounded(.030, .018, .0008, 1), [rounded(.016, .0050, .0008, 1)], .0016, grey, at=T(x * .074, H / 2 + .0080, .0003))
        p.box((.011, .020, .0012), (x * .074, H / 2 + .0100, .0026), grey, .0002, 1)
    p.tube(curve([(-.066, H / 2 + .0060, .0036), (-.030, H / 2 + .0036, .0032), (.010, H / 2 + .0060, .0032), (.066, H / 2 + .0060, .0036)], 8), .0005, lead, 6)
    p.lathe([(0, .0010), (.0058, .0014), (.0066, .0024), (.0066, .0040), (.0058, .0050), (.0044, .0050), (.0040, .0046), (0, .0046)], lead, T(-.016, H / 2 + .0046, 0), 26)


def amarit(p):
    """Copper, beaten thin and mended once, tied on with colored cord. The mend is filled with gold, so that it shows."""
    c = C["amarit"]
    cop, gold, cord = mat("metal", (.66, .33, .17), rough=.40, hammer=.006, dent=.08, tarnish=.15), mat("metal", (.80, .56, .20), rough=.28, tarnish=.05), mat("cloth", c["second"], thread=.5, second=(.50, .16, .06), fuzz=.5)
    p.slab(rounded(W, H, .012, 7), windows(.005), .0034, cop, .0010, at=T(0, 0, .0002))
    fields(p, .0030)
    p.tube([(-.0320 + .0006 * math.sin(i * 1.9), -H / 2 + .002 + i * (H - .004) / 14, .0036) for i in range(15)], .0007, gold, 7)
    for x in (-1, 1):
        u = x * .040
        p.lathe([(.0032, .0035), (.0054, .0035), (.0054, .0043), (.0032, .0043), (.0032, .0035)], gold, T(u, H / 2 - .0026, 0), 20)
        p.tube(curve([(u, H / 2 - .0026, .0046), (u * .96, H / 2 + .0060, .0052), (u * .5, H / 2 + .0150, .0036), (0, H / 2 + .0180, .0032)], 8), .0015, cord, 9)
        p.lathe([(0, .0036), (.0028, .0040), (.0034, .0056), (.0024, .0070), (0, .0074)], cord, T(u, H / 2 - .0026, 0), 14)
    p.lathe([(.0050, 0), (.0050, .0042), (.0068, .0050), (.0062, .0062), (0, .0070)], gold, T(0, H / 2 + .0170, 0), 26)


def lorune(p):
    """Grown, not cut: one leaf-shaped plate of bronze that bends round three openings, held by a living-looking tendril."""
    c = C["lorune"]
    bronze, pale = mat("metal", c["accent"], rough=.34, patina=(.07, .17, .11)), mat("wood", c["second"], axis="x", ring=5, rough=.46)
    o = super_(W + .004, H + .004, 7, 72)
    p.slab(o, windows(.010, F - .0005), .0032, pale, .0010, at=T(0, 0, .0004))
    fields(p, .0029)
    p.tube([(x, y, .0032) for x, y in super_(W + .002, H + .002, 7, 72)], .0013, bronze, 8, closed=True)
    for x in (-1, 1):
        p.tube(curve([(x * .5 * STEP, -H / 2, .0036), (x * .5 * STEP + .0009, -.016, .0042), (x * .5 * STEP - .0009, .016, .0042), (x * .5 * STEP, H / 2, .0036)], 8), .0012, bronze, 8)
        p.tube(curve([(x * .070, H / 2 + .0005, .0034), (x * .060, H / 2 + .0090, .0040), (x * .030, H / 2 + .0140, .0034), (x * .010, H / 2 + .0190, .0032), (0, H / 2 + .0200, .0032)], 8), lambda t: .0010 + .0008 * t, bronze, 9)
    p.lathe([(.0052, 0), (.0052, .0040), (.0062, .0050), (.0040, .0070), (0, .0076)], bronze, T(0, H / 2 + .0195, 0), 24)


def kesh(p):
    """Three identical tiles on a rail. Each can be swapped without touching the others."""
    c = C["kesh"]
    body, rail, lime = mat("plastic", c["hull"], rough=.48), mat("plastic", c["second"], rough=.42), mat("plastic", c["accent"], rough=.42)
    p.box((W - .002, .010, .0014), (0, H / 2 + .0030, .0009), rail, .0004, 1)
    p.box((W - .002, .008, .0014), (0, -.018, .0009), rail, .0004, 1)
    for k in range(3):
        x = (k - 1) * STEP
        p.slab([(x + u, v) for u, v in rounded(STEP - .0012, H, .0026, 2)], [[(x + u, v) for u, v in rounded(F + .0002, F + .0002, .0012, 2)]], .0024, body, .0006, at=T(0, 0, .0018))
        p.box((.016, .0072, .0028), (x, H / 2 + .0042, .0030), lime, .0006, 2)
        p.box((.0100, .0010, .0006), (x, H / 2 + .0042, .0046), rail, 0)
    fields(p, .0040)
    for x in (-1, 1):
        p.slab(rounded(.020, .014, .0020, 2), [ngon(18, .0030)], .0022, rail, at=T(x * .032, H / 2 + .0140, .0002))
        p.lathe([(.0046, .0024), (.0046, .0036), (.0036, .0042), (0, .0042)], lime, T(x * .032, H / 2 + .0140, 0), 22)


def joined(p):
    """One white piece without an edge, that holds on by itself. The first field is smooth: nothing here belongs to one of them."""
    white = mat("glaze", C["joined"]["hull"], rough=.20, chip=0)
    o = lambda q: super_(W + .004 - q, H + .008 - q, 8, 72)            # noqa: E731
    p.slab(o(.0012), [[(x + STEP / 2 + (k - .5) * STEP, y) for x, y in super_(F + .0006, F + .0006, 16, 48)] for k in range(2)], .0036, white, .0010)
    p.loft([[(x, y, z) for x, y in o(q)] for z, q in ((.0001, .004), (.0006, .0004), (.0020, 0), (.0031, .0004), (.0036, .0012))], white, cap=False)
    fields(p, .0030, owner=C["joined"]["hull"], shut=.0040, size=F - .004)


def plain(p):
    """For things that belong to no culture: a grey clip-on plate."""
    grey, dark, s = mat("plastic", (.30, .31, .32), rough=.5), mat("plastic", C["none"]["second"], rough=.5), steel()
    p.slab(rounded(W, H, .004, 4), windows(.002), .0036, grey, .0010, at=T(0, 0, .0002))
    fields(p, .0032)
    for x in (-1, 1):
        p.box((.026, .020, .0026), (x * .066, H / 2 + .0060, .0030), dark, .0010, 2)
        p.cyl((x * .066 - .009, H / 2 + .0130, .0036), (x * .066 + .009, H / 2 + .0130, .0036), .0022, s, seg=16)
        p.bolt((x * .066, H / 2 + .0045, .0042), Z, .0028, s, "round", .0014)


def make(name):
    who = name[:-4]
    c = C["none" if who == "plain" else who]
    Asset(name, os.path.join(OUT, name + ".glb"), 1024, 0, c["dirt"], 70 + ALL.index(name))
    p = Part("Tag")
    p.m = R(90, "X")
    globals()[who](p)
    show = dict(zip(("owner", "contents", "handling"), EXAMPLE[who]))   # an example in each field; a game puts its own pictures there
    kit.S.look["cards"] = {"Field_" + k.capitalize(): f"{k}/{v}.png" for k, v in show.items() if v}
    kit.finish([(p, f"Field_{k}") for k in ("Owner", "Contents", "Handling")])


if __name__ == "__main__":
    kit.build([a for a in sys.argv if a in ALL] or ALL, make)
