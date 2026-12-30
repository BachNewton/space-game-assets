"""Builds people-kit-tenders: every part of a tall Tender on one skeleton, and kit.json, which says how parts combine.

    python ..\\tools\\run_blender.py build_tender_kit.py
Takes the skeleton and clips from tender_crew.glb. Writes tender_kit.glb, kit.json, people.json and colors/.
kit.json has the fields of the other species' kits, so tools\\people_roll.py works on it unchanged:
  outfits    chassis (trunk and pelvis). Those that start with duty_ carry a band in the color of the job, and rank bars
  faces      heads; hair: the handle on top; hair_colors: the color of brow and handle; skin_tones: paint
  gear       arms, hands and legs too: one slot each, and the last choice in every slot has chance 1, so nobody goes without
Why everything fits: all parts meet at the same graphite joints (neck, waist, shoulders, wrists, hips, pack latch), and
stay inside the space the first Tender takes up. Every part is rigid on its bones.
"""
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")]
import numpy as np
import build_tender as bt
import people_roll
from build_tender import *

OUT = os.path.join(HERE, "people-kit-tenders")
DETAIL = .59
P, G, ST, L = "Skin", "Graphite", "Steel", "Tender light"
LEFT, RIGHT, LEG, ROLE, GEAR, PATCH, WOOL, CANVAS = "Left arm paint", "Right arm paint", "Leg paint", "Role paint", "Gear paint", "Patch paint", "Scarf wool", "Canvas"
PLATES = ["Plate one", "Plate two", "Plate three"]

# ------------------------------------------------------------------ colors
PAINTS = dict(cream=(.62, .58, .50), sage=(.27, .36, .24), sky=(.25, .39, .47), butter=(.62, .45, .17), brick=(.36, .115, .075), slate=(.115, .135, .16), pearl=(.60, .62, .62), rose=(.52, .27, .23))
TRIMS = dict(marigold=(.72, .32, .040), turquoise=(.055, .34, .33), navy=(.030, .085, .24), coral=(.62, .13, .085), cream=(.62, .58, .50), brass=(.50, .33, .12), pewter=(.30, .30, .29))
OLD = ["brass", "pewter"]
TONE_TRIM = dict(cream=["marigold", "turquoise", "navy", "coral"], sage=["marigold", "cream", "navy"], sky=["marigold", "cream", "coral"], butter=["turquoise", "navy", "cream"], brick=["cream", "turquoise", "marigold"],
                 slate=["marigold", "turquoise", "coral", "cream"], pearl=["marigold", "turquoise", "navy", "coral"], rose=["cream", "navy", "turquoise"])
DYES = {k: v for k, v in TRIMS.items() if k not in OLD} | dict(moss=(.13, .20, .10), plum=(.155, .045, .115), stone=(.24, .23, .21), canvas=(.34, .27, .16), olive=(.15, .15, .08))


def materials():
    reset()
    material(P, PAINTS["cream"], .15, .45)
    material(G, (.040, .043, .048), .35, .5)
    material(ST, (.42, .43, .44), .95, .32)
    material(L, MINT, 0, .4, 1.1)
    for n, c in ((LEFT, "turquoise"), (RIGHT, "marigold"), (LEG, "navy"), (ROLE, "moss"), (GEAR, "coral"), (PATCH, "stone"), (PLATES[0], "turquoise"), (PLATES[1], "marigold"), (PLATES[2], "navy")):
        material(n, DYES[c], .2, .45)
    material(WOOL, DYES["coral"], 0, .9), material(CANVAS, DYES["canvas"], 0, .85)
    material("Decal cream", (.72, .68, .58), 0, .5), material("Bare metal", (.20, .185, .165), .55, .55), material("Leaf", (.075, .19, .045), 0, .7), material("Soil", (.05, .032, .022), 0, .9), material("Clay pot", (.40, .15, .07), 0, .75)
    SLOT.update({"Tender enamel": SLOT[P], "Coral part": SLOT[GEAR]})            # so the thruster pack can be borrowed as it is
    for n in FACE:                                                              # parts of a head: turned into one palette material afterwards
        material(n, FACE[n][0] or (.5, .5, .5))


FACE = {"f_paint": (None, .45, .15, 0), "f_trim": (None, .45, .2, 0), "f_graphite": ((.040, .043, .048), .5, .35, 0), "f_steel": ((.42, .43, .44), .32, .95, 0), "f_glass": ((.010, .016, .016), .16, 0, 0),
        "f_light": (MINT, .4, 0, 1), "f_worn": ((.20, .185, .165), .55, .55, 0), "f_mark": ((.72, .68, .58), .5, 0, 0)}
srgb = lambda x: np.where(x < .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)


def picture(name, value, data=False):
    im = bpy.data.images.new(name, 32, 32)
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    px = np.ones((32, 32, 4), np.float32)
    for i, k in enumerate(FACE):
        px[i // 4 * 8:i // 4 * 8 + 8, i % 4 * 8:i % 4 * 8 + 8, :3] = value(k)
    im.pixels.foreach_set(px.ravel())
    im.pack()
    return im


def colors_of(paint, trim):
    return lambda k: srgb(np.array(PAINTS[paint] if k == "f_paint" else TRIMS[trim] if k == "f_trim" else FACE[k][0]))


def face_material():
    m = bpy.data.materials.new("Tender_Face")
    m.use_nodes = True
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    ims = [picture("tender_face_color", colors_of("cream", "marigold")), picture("tender_face_rough", lambda k: (0, FACE[k][1], FACE[k][2]), True), picture("tender_face_light", lambda k: srgb(np.array(MINT)) * FACE[k][3])]
    t = [nt.nodes.new("ShaderNodeTexImage") for _ in ims]
    for a, im in zip(t, ims):
        a.image, a.interpolation = im, "Closest"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t[0].outputs[0], b.inputs["Base Color"]), nt.links.new(t[1].outputs[0], sep.inputs[0]), nt.links.new(t[2].outputs[0], b.inputs["Emission Color"])
    nt.links.new(sep.outputs["Green"], b.inputs["Roughness"]), nt.links.new(sep.outputs["Blue"], b.inputs["Metallic"])
    b.inputs["Emission Strength"].default_value = 1.1
    return m


# ------------------------------------------------------------------ chassis
SHAPES = dict(
    drum=dict(rows=TORSO, n=2.4, hip=PELVIS, hn=2.4, lamp="round"),
    crate=dict(rows=[(1.012, .140, .104, 0), (1.020, .160, .118, 0), (1.05, .170, .126, 0), (1.14, .174, .130, 0), (1.225, .172, .128, 0), (1.262, .160, .116, 0), (1.275, .140, .098, 0), (1.280, .070, .062, 0)], n=5,
               hip=[(.775, .070, .066, 0), (.785, .112, .084, 0), (.82, .130, .098, 0), (.90, .130, .098, 0), (.920, .114, .084, 0), (.926, .080, .066, 0)], hn=5, lamp="bar"),
    barrel=dict(rows=[(1.000, .100, .088, 0), (1.010, .140, .118, 0), (1.06, .170, .138, 0), (1.14, .182, .144, 0), (1.21, .172, .138, 0), (1.255, .144, .118, 0), (1.274, .118, .096, 0), (1.280, .060, .058, 0)], n=2,
                hip=[(.774, .056, .056, 0), (.790, .098, .086, 0), (.83, .134, .108, 0), (.885, .140, .112, 0), (.918, .118, .098, 0), (.926, .080, .074, 0)], hn=2, lamp="round", hoops=(1.055, 1.215)),
    slim=dict(rows=[(1.050, .070, .062, 0), (1.056, .092, .078, 0), (1.09, .118, .096, 0), (1.15, .150, .118, 0), (1.21, .166, .124, 0), (1.250, .148, .110, 0), (1.270, .108, .086, 0), (1.280, .060, .056, 0)], n=2.3,
              hip=[(.776, .056, .054, 0), (.788, .096, .076, 0), (.82, .124, .092, 0), (.862, .122, .090, 0), (.890, .098, .076, 0), (.896, .078, .066, 0)], hn=2.3, lamp="dots"),
    bell=dict(rows=[(.998, .110, .096, 0), (1.004, .152, .122, 0), (1.03, .184, .142, 0), (1.09, .186, .145, 0), (1.16, .166, .134, 0), (1.225, .140, .116, 0), (1.262, .112, .094, 0), (1.280, .066, .062, 0)], n=2.6,
              hip=[(.772, .062, .062, 0), (.785, .100, .086, 0), (.83, .130, .104, 0), (.875, .128, .102, 0), (.898, .106, .086, 0), (.904, .080, .070, 0)], hn=2.6, lamp="bar"),
    field=dict(rows=[(1.010, .130, .104, 0), (1.020, .158, .122, 0), (1.06, .176, .134, 0), (1.14, .182, .136, 0), (1.21, .176, .130, 0), (1.248, .150, .112, 0), (1.268, .110, .088, 0), (1.276, .060, .058, 0)], n=3.4,
               hip=[(.772, .062, .062, 0), (.785, .108, .088, 0), (.83, .138, .106, 0), (.895, .138, .106, 0), (.918, .116, .092, 0), (.926, .080, .070, 0)], hn=3.4, lamp="bar"),
)


def band(m, rows, n, z0, z1, grow, mat, bone, sides=44, sink=-.004):
    """A flat band around a stacked shape."""
    k = m.fit(sides)
    def loop(z, g):
        _, rx, ry, yc = at_z(rows, z)
        return [Vector(((rx + g) * se(math.cos(2 * math.pi * i / k), n), yc + (ry + g) * se(math.sin(2 * math.pi * i / k), n), z)) for i in range(k)]
    m.loops([loop(z0, sink), loop(z0 + .0012, grow), loop(z1 - .0012, grow), loop(z1, sink)], mat, [bone], cap=False)


def chassis(m, shape, duty):
    q = SHAPES[shape]
    rows, n, C, H = q["rows"], q["n"], ["chest"], ["hips"]
    m.stack(rows, P, C, sides=44, per=3, n=n)
    m.stack(q["hip"], P, H, sides=40, per=3, n=q["hn"])
    m.stack([(.870, .078, .070, 0), (1.07 if shape == "slim" else 1.04, .078, .070, 0)], G, ["spine"], per=1, sides=28)
    for z in (.914, .938, .962, .986, 1.010, 1.034) if shape == "slim" else (.940, .966, .992):
        m.ring((0, 0, z), Z, .078 if shape == "slim" else .090, .0125, G, ["spine"], squash=.87, sides=32, rnd=8, tall=.95)
    m.stack([(1.265, .046, .046, 0), (1.40, .046, .046, 0)], G, ["neck"], per=1, sides=24)
    for z in (1.300, 1.326, 1.352):
        m.ring((0, 0, z), Z, .046, .0115, G, ["neck"], sides=28, tall=1.0)
    front = skin_of(rows, n, 1.17, flat=True)
    if q["lamp"] == "round":
        m.decal(front, (0, 0), (.026, .026), ST, C, grow=.004, sides=32, rings=2)
        m.decal(front, (0, 0), (.0185, .0185), L, C, grow=.0055, dome=.003, sides=28, rings=3)
    elif q["lamp"] == "bar":
        m.decal(front, (0, 0), (.040, .0140), ST, C, grow=.004, n=5, sides=32, rings=2)
        m.decal(front, (0, 0), (.033, .0078), L, C, grow=.0055, dome=.002, n=5, sides=32, rings=2)
    elif q["lamp"] == "dots":
        for i in (-1, 0, 1):
            m.decal(front, (0, i * .022), (.0088, .0088), ST, C, grow=.0035, sides=20, rings=1)
            m.decal(front, (0, i * .022), (.0062, .0062), L, C, grow=.005, dome=.0015, sides=20, rings=2)
    if q.get("hoops"):
        for z in q["hoops"]:
            band(m, rows, n, z - .011, z + .011, .0045, G, "chest")
    x = min(.080, at_z(rows, 1.2)[1] * .46)                                     # the ships it calls home
    for i, c in enumerate(PLATES):
        m.decal(front, (x + (i - .4) * .0175, -.004), (.0066, .0140), c, C, grow=.0045, n=5, sides=20, rings=1)
    # the latch every pack fits, always at the same place
    y = LATCH.y - .010
    m.puck((0, y - .030, 1.15), Y, .066, .070, G, C, .006, sides=36)
    m.ring((0, y + .004, 1.15), Y, .040, .006, ST, C, sides=28)
    m.puck((0, y + .004, 1.15), Y, .020, .010, L, C, .002, sides=20)
    for sx in (-1, 1):
        m.blob((sx * .092, 0, .80), (.052, .052, .052), G, H)
    if shape == "field":                                                       # a rail around the neck, pouches on chest and hips
        m.ring((0, 0, 1.306), Z, .132, .0085, G, C, squash=.94, sides=40, tall=1)
        for a in (40, 140, 220, 320):
            a = math.radians(a)
            m.hose([(.112 * math.cos(a), .100 * math.sin(a), 1.235), (.128 * math.cos(a), .120 * math.sin(a), 1.270), (.132 * math.cos(a), .124 * math.sin(a), 1.306)], .0070, G, C, per=3, sides=8)
        low = skin_of(rows, n, 1.09, flat=True)
        for u in (-.060, .060):
            m.decal(low, (u, -.026), (.046, .024), CANVAS, C, grow=.012, n=5, sides=24, rings=2)
            m.decal(low, (u, -.009), (.048, .0085), GEAR, C, grow=.0145, n=5, sides=24, rings=1)
        hip = skin_of(q["hip"], q["hn"], .86, flat=True)
        for u in (-.075, 0, .075):
            m.decal(hip, (u, 0), (.030, .026), CANVAS, H, grow=.012, dome=.003, n=5, sides=24, rings=2)
        band(m, q["hip"], q["hn"], .872, .890, .0165, GEAR, "hips")
    if duty:
        z = 1.232 if shape in ("crate", "field", "drum") else 1.222
        band(m, rows, n, z - .013, z + .010, .0032 if shape != "barrel" else .0060, ROLE, "chest")
        for i in range(4):
            m.decal(front, (-x + (.4 - i) * .0125 + .008, -.004), (.0036, .0120), ST, C, grow=.0045, n=5, sides=14, rings=1, part=f"Rank_{i + 1}")


def belt(m, shape):
    q = SHAPES[shape]
    z = .852 if shape in ("slim", "bell") else .872
    band(m, q["hip"], q["hn"], z - .015, z + .015, .0045, CANVAS, "hips")
    r = at_z(q["hip"], z)
    m.rbox((0, -r[2] - .006, z), (.040, .010, .034), ST, ["hips"], .003)
    for sx in (-1, 1):
        a = math.radians(-90 + sx * 128)
        m.rbox((r[1] * 1.0 * math.cos(a) + sx * .004, r[2] * math.sin(a) * 1.0 + .024, z - .002), (.052, .036, .046), CANVAS, ["hips"], .008)
        m.rbox((r[1] * 1.0 * math.cos(a) + sx * .004, r[2] * math.sin(a) * 1.0 + .026, z + .018), (.056, .042, .018), GEAR, ["hips"], .006)


# ------------------------------------------------------------------ paint marks and wear, laid on each chassis
SEGMENTS = dict(top=(0, 2, 1, 0), high_l=(-1, 1, 0, 1), high_r=(1, 1, 0, 1), mid=(0, 0, 1, 0), low_l=(-1, -1, 0, 1), low_r=(1, -1, 0, 1), bottom=(0, -2, 1, 0))
DIGITS = {"0": "top high_l high_r low_l low_r bottom", "1": "high_r low_r", "2": "top high_r mid low_l bottom", "3": "top high_r mid low_r bottom", "4": "high_l high_r mid low_r", "5": "top high_l mid low_r bottom",
          "6": "top high_l mid low_l low_r bottom", "7": "top high_r low_r", "8": "top high_l high_r mid low_l low_r bottom", "9": "top high_l high_r mid low_r bottom"}
NUMBERS = dict(drum=("74", "20"), crate=("38", "05"), barrel=("61", "93"), slim=("17", "42"), bell=("56", "80"), field=("29", "64"))


def mark(m, kind, shape):
    q = SHAPES[shape]
    rows, n, C, M = q["rows"], q["n"], ["chest"], "Decal cream"
    zc = 1.105 if shape == "slim" else 1.090
    on = skin_of(rows, n, zc, flat=True)
    k = .82 if shape == "slim" else 1.0
    if shape == "field":                                                       # between the lamp and the pouches there is less room
        on, k = skin_of(rows, n, 1.128, flat=True), .74
    dark = lambda u, wide, tall: m.decal(on, (u, 0), (wide * k, tall * k), G, C, grow=.0022, n=5, sides=28, rings=2)     # stickers bring their own background, so they show on any paint
    if kind == "daisy":
        m.decal(on, (-.056 * k, 0), (.0275 * k, .0275 * k), G, C, grow=.0022, sides=28, rings=2)
        for i in range(7):
            a = 2 * math.pi * i / 7 + math.pi / 2
            m.decal(on, (-.056 * k + .0145 * k * math.cos(a), .0145 * k * math.sin(a)), (.0070 * k, .0070 * k), M, C, grow=.0034, sides=16, rings=1)
        m.decal(on, (-.056 * k, 0), (.0076 * k, .0076 * k), GEAR, C, grow=.0042, sides=16, rings=1)
    elif kind in ("number", "old_number"):
        dark(-.058 * k, .036, .0290)
        for j, digit in enumerate(NUMBERS[shape][kind == "old_number"]):
            for s in DIGITS[digit].split():
                u, w, wide, tall = SEGMENTS[s]
                m.decal(on, (k * (-.0745 + j * .033 + u * .0085), k * w * .0095), (k * (.0110 if wide else .0030), k * (.0122 if tall else .0030)), M, C, grow=.0034, n=6, sides=12, rings=1)
    elif kind == "stripes":
        low = zc if shape != "field" else 1.078
        for w, c in ((-.013, M), (-.003, G), (.007, M)):
            band(m, rows, n, low + w - .0044, low + w + .0044, .0020, c, "chest")
    elif kind == "checks":
        dark(0, .062, .0155)
        for i in range(8):
            for j in range(2):
                if (i + j) % 2:
                    m.decal(on, ((i - 3.5) * .0135 * k, (j - .5) * .0135 * k), (.0067 * k, .0067 * k), M, C, grow=.0032, n=14, sides=16, rings=1)
    elif kind == "scuffs":
        rnd = np.random.RandomState(len(shape) * 7)
        for u, w, big in ((-.108, .036, 1), (.088, -.020, 1.3), (.020, -.046, .8), (-.060, -.050, 1), (.118, .032, .7)):
            blot(m, skin_of(rows, n, 1.10, flat=True), u * at_z(rows, 1.10 + w)[1] / .185, w * (.55 if shape == "slim" and w < 0 else 1), .013 * big, rnd, "Bare metal", C, .0018)
        for u, w in ((-.06, .035), (.075, -.020)):
            blot(m, skin_of(q["hip"], q["hn"], .84, flat=True), u, w * .6, .010, rnd, "Bare metal", ["hips"], .0018)
    elif kind == "patched":
        side = skin_of(rows, n, 1.125, -45)
        for on2, u, w, a, b in ((side, 0, 0, .034, .030), (skin_of(rows, n, 1.17, 115), .0, .0, .026, .036)):
            m.decal(on2, (u, w), (a, b), PATCH, C, grow=.0042, n=6, sides=28, rings=2)
            for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                m.puck(on2(u + i * a * .74, w + j * b * .74, .0050), on2(u + i * a * .74, w + j * b * .74, .05) - on2(u + i * a * .74, w + j * b * .74, 0), .0036, .004, ST, C, .001, sides=10)


def blot(m, on, u, w, size, rnd, mat, bone, grow):
    """Where the paint has worn through: an uneven, flat spot."""
    k = 18
    ph = rnd.rand(3) * 6.3
    wide = 1 + .9 * rnd.rand()
    rim = [1 + .22 * math.sin(2 * a + ph[0]) + .16 * math.sin(3 * a + ph[1]) + .12 * math.sin(5 * a + ph[2]) for a in (2 * math.pi * i / k for i in range(k))]
    m.loops([[on(u + size * wide * r * rim[i] * math.cos(2 * math.pi * i / k), w + size * r * rim[i] * math.sin(2 * math.pi * i / k), g) for i in range(k)] for r, g in ((.05, grow), (.55, grow), (1, grow), (1.02, -.003))], mat, bone)


# ------------------------------------------------------------------ arms and hands: each one meets the next at the same ball joint
def line(sx):
    d = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z))
    return d, Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))


def arm_part(m, kind, t):
    sx = 1 if t == "L" else -1
    d, o = line(sx)
    hinge = d.cross(Y).normalized()
    ua, fa, C = [f"upper_arm_{t}"], [f"forearm_{t}"], LEFT if t == "L" else RIGHT
    e = o + d * A1
    m.tube(o - X * sx * .118, X * sx, [(0, .034, .034), (.118, .034, .034)], G, [f"shoulder_{t}"], per=1)
    m.blob(o, (.050, .050, .050), G, ua)
    m.puck(e, hinge, .035, .062, G, fa, .006)
    m.puck(e, hinge, .020, .070, ST, fa, .003, sides=20)
    if kind in ("shell", "cuff"):
        m.tube(o, d, [(.04, .027, .027), (A1, .027, .027)], G, ua, per=1, sides=18)
        m.tube(e, d, [(.0, .026, .026), (A2 - .01, .024, .024)], G, fa, per=1, sides=18)
    if kind == "shell":
        m.tube(o, d, [(-.056, .012, .012), (-.050, .034, .032), (-.030, .058, .054), (.000, .067, .061), (.035, .065, .059), (.052, .060, .055), (.054, .050, .046)], C, ua, sides=28)
        m.tube(o, d, [(.074, .034, .032), (.080, .043, .040), (.12, .046, .043), (.180, .043, .040), (.187, .034, .032)], P, ua, sides=24)
        m.tube(e, d, [(.040, .036, .034), (.046, .048, .045), (.085, .056, .052), (.135, .054, .050), (.186, .046, .042), (.193, .036, .033)], P, fa, sides=28)
    elif kind == "cuff":                                                       # widens to the wrist, like a rolled-down sleeve
        m.tube(o, d, [(-.056, .012, .012), (-.050, .036, .034), (-.026, .060, .056), (.010, .064, .059), (.060, .055, .051), (.130, .046, .043), (.180, .042, .039), (.187, .032, .030)], P, ua, sides=28)
        m.tube(e, d, [(.040, .032, .030), (.046, .040, .038), (.100, .046, .043), (.160, .053, .049), (.190, .056, .052), (.196, .050, .046), (.190, .040, .036)], P, fa, sides=28)
        m.tube(e, d, [(.154, .046, .042), (.155, .0565, .0525), (.183, .0590, .0550), (.184, .046, .042)], C, fa, sides=28, per=1, cap=False)
    elif kind == "piston":
        v = d.cross(hinge)
        m.tube(o, d, [(-.056, .012, .012), (-.050, .036, .036), (-.026, .058, .056), (.006, .060, .058), (.026, .054, .052), (.030, .044, .042)], C, ua, sides=28)
        m.tube(o, d, [(.02, .021, .021), (A1, .021, .021)], ST, ua, per=1, sides=18)
        m.tube(e, d, [(0, .020, .020), (A2 - .005, .020, .020)], ST, fa, per=1, sides=18)
        for s in (-1, 1):
            m.tube(o + Y * s * .030, d, [(.050, .010, .010), (.054, .0135, .0135), (.140, .0135, .0135), (.144, .010, .010)], G, ua, per=1, sides=14)
            m.tube(o + Y * s * .030, d, [(.140, .0070, .0070), (A1 - .020, .0070, .0070)], ST, ua, per=1, sides=10)
            m.tube(e + Y * s * .027, d, [(.050, .0070, .0070), (.120, .0070, .0070)], ST, fa, per=1, sides=10)
        m.tube(o, d, [(.052, .020, .030), (.054, .026, .046), (.076, .026, .046), (.078, .020, .030)], P, ua, per=1, sides=24)
        m.tube(e, d, [(.112, .030, .030), (.118, .046, .044), (.150, .050, .047), (.186, .046, .043), (.192, .036, .033)], P, fa, sides=26)
        m.tube(e, d, [(.036, .024, .030), (.038, .030, .042), (.056, .030, .042), (.058, .024, .030)], G, fa, per=1, sides=24)
    elif kind == "hose":                                                       # soft bellows between hard rings
        m.tube(o, d, [(-.056, .012, .012), (-.050, .034, .032), (-.030, .056, .053), (.004, .062, .058), (.030, .058, .054), (.034, .044, .040)], P, ua, sides=28)
        m.tube(o, d, [(.02, .030, .030), (A1, .028, .028)], G, ua, per=1, sides=18)
        m.tube(e, d, [(0, .028, .028), (A2 - .008, .024, .024)], G, fa, per=1, sides=18)
        for i in range(7):
            m.ring(o + d * (.050 + i * .0215), d, .0300, .0108, G, ua, sides=22, rnd=6, tall=.9)
        for i in range(4):
            m.ring(e + d * (.050 + i * .0205), d, .0295, .0105, G, fa, sides=22, rnd=6, tall=.9)
        m.tube(e, d, [(.128, .034, .032), (.132, .045, .042), (.160, .048, .045), (.188, .044, .041), (.193, .035, .032)], C, fa, sides=26)


def finger(m, w, d, t, y, thick, wide=1.0, long=0.0, fan=0.0):
    f = (d + Vector((0, fan, 0))).normalized()
    b = w + d * PALM + Vector((0, y, 0))
    r = lambda q, a: (q, a * wide, a)
    m.tube(b - f * .006, f, [r(0, thick * .7), r(.006, thick), r(F1 + .003, thick * .97)], G, [f"fingers_{t}"], sides=12, per=2)
    k = b + f * F1
    m.tube(k - f * .004, f, [r(0, thick * .85), r((F2 + long) * .6, thick * .95), r((F2 + long) * .9, thick * .80), r(F2 + long + .004, thick * .42)], G, [f"fingertips_{t}"], sides=12, per=2)


def hand_part(m, kind, t):
    sx = 1 if t == "L" else -1
    d, o = line(sx)
    w, ha = o + d * (A1 + A2), [f"hand_{t}"]
    m.blob(w, (.026, .026, .026), G, ha, u=16, v=10)
    if kind in ("three_finger", "mitten", "gripper"):
        m.tube(w, d, [(.010, .022, .016), (.016, .032, .021), (.040, .044, .0225), (.068, .046, .0215), (.084, .040, .018), (.088, .030, .012)], P, ha, sides=24)
        b = w + d * .032 + Vector((0, -.032, 0))
        td = (d + Vector((0, -.95, 0))).normalized()
        q = 1.35 if kind == "gripper" else 1.0
        m.blob(b, (.0165 * q,) * 3, G, ha, u=12, v=8)
        m.tube(b, td, [(0, .0135 * q, .0135), (.030, .0130 * q, .0128), (.052, .0118 * q, .0110), (.064, .0060 * q, .0055)], G, ha, sides=12, per=2)
    if kind == "three_finger":
        for i in range(3):
            y = -.0285 + i * .0285
            m.blob(w + d * PALM + Vector((0, y, 0)), (.0125, .0125, .0125), G, ha, u=12, v=8)
            finger(m, w, d, t, y, .0121, 1, .004 if i == 1 else 0, (i - 1) * .05)
    elif kind == "gripper":                                                    # two wide fingers
        for y in (-.019, .022):
            m.blob(w + d * PALM + Vector((0, y, 0)), (.0145, .017, .0130), G, ha, u=12, v=8)
            finger(m, w, d, t, y, .0125, 1.42, .002, y * 1.6)
    elif kind == "mitten":
        m.tube(w, d, [(PALM - .012, .036, .011), (PALM + .004, .036, .0118)], G, ha, sides=20, per=1)
        finger(m, w, d, t, 0, .0122, 3.1, .004)
    elif kind == "driver":                                                     # a hand that is a tool: a driver with its spare bits around it
        m.tube(w, d, [(.012, .024, .024), (.018, .036, .036), (.070, .038, .038), (.082, .034, .034), (.086, .026, .026)], P, ha, sides=24)
        m.tube(w, d, [(.026, .030, .030), (.027, .0400, .0400), (.046, .0405, .0405), (.047, .030, .030)], GEAR, ha, sides=24, per=1, cap=False)
        m.tube(w, d, [(.082, .020, .020), (.110, .017, .017), (.114, .010, .010)], G, ha, sides=18, per=1)
        m.tube(w, d, [(.110, .0062, .0062), (.158, .0062, .0062), (.170, .0030, .0085), (.172, .0015, .0080)], ST, ha, sides=12, per=1)
        v = d.cross(Y).normalized()
        for i in range(5):
            a = 2 * math.pi * i / 5
            m.tube(w + (Y * math.cos(a) + v * math.sin(a)) * .0265, d, [(.080, .0040, .0040), (.100, .0040, .0040), (.104, .0020, .0020)], ST, ha, sides=8, per=1)
    elif kind == "lantern":
        m.tube(w, d, [(.012, .024, .024), (.018, .034, .034), (.050, .036, .036), (.080, .044, .044), (.104, .050, .050), (.110, .048, .048), (.106, .042, .042)], P, ha, sides=26)
        m.tube(w, d, [(.092, .038, .038), (.104, .0425, .0425), (.109, .036, .036), (.112, .018, .018)], L, ha, sides=26, per=2)
        m.tube(w, d, [(.028, .028, .028), (.029, .0385, .0385), (.044, .0390, .0390), (.045, .028, .028)], GEAR, ha, sides=24, per=1, cap=False)


# ------------------------------------------------------------------ legs, always a pair
def legs_part(m, kind):
    for t, sx in (("L", 1), ("R", -1)):
        th, sh, ft = [f"thigh_{t}"], [f"shin_{t}"], [f"foot_{t}"]
        ax, kx, sxx = sx * .0945, sx * .097, sx * .0985
        m.stack([(.47, .034, .034, -.003), (.80, .034, .034, 0)], G, th, x=ax, per=1, sides=18)
        k = Vector((kx, -.004, .445))
        m.puck(k, X, .046, .078, G, sh, .008)
        m.puck(k, X, .026, .088, ST, sh, .003, sides=20)
        if kind != "strut":
            m.stack([(.115, .032, .032, .008), (.44, .032, .032, -.003)], G, sh, x=sxx, per=1, sides=18)
        m.blob((sx * .100, .010, .102), (.036, .036, .036), G, ft, u=16, v=10)
        if kind in ("shell", "treads"):
            m.stack([(.512, .046, .050, -.002), (.520, .056, .062, -.002), (.60, .064, .071, 0), (.70, .068, .075, .002), (.745, .062, .068, .002), (.757, .048, .054, .002)], P, th, x=sx * .0955, sides=28)
        elif kind == "boots":
            m.stack([(.512, .046, .050, -.002), (.518, .054, .060, -.002), (.58, .058, .064, 0), (.70, .064, .071, .002), (.745, .060, .066, .002), (.757, .048, .054, .002)], LEG, th, x=sx * .0955, sides=28)
        elif kind == "strut":
            m.stack([(.600, .040, .044, 0), (.606, .054, .060, 0), (.66, .062, .069, .001), (.72, .064, .071, .002), (.750, .056, .062, .002), (.757, .046, .052, .002)], P, th, x=sx * .0955, sides=28)
            m.stack([(.505, .040, .044, -.002), (.508, .050, .055, -.002), (.536, .051, .056, -.002), (.539, .040, .044, -.002)], LEG, th, x=sx * .0955, sides=26, per=1)
        elif kind == "bellows":
            m.stack([(.690, .046, .050, 0), (.696, .058, .064, 0), (.73, .062, .069, .002), (.750, .056, .062, .002), (.757, .046, .052, .002)], P, th, x=sx * .0955, sides=28)
            for i in range(8):
                m.ring((ax, -.001, .520 + i * .0222), Z, .0370, .0115, G, th, sides=24, rnd=6, tall=.9)
        # shin
        if kind == "shell":
            m.stack([(.140, .046, .050, .008), (.148, .058, .062, .008), (.20, .064, .070, .007), (.30, .064, .071, .003), (.36, .057, .062, .001), (.385, .050, .054, 0), (.391, .040, .044, 0)], LEG, sh, x=sxx, sides=28)
        elif kind == "boots":
            m.stack([(.128, .062, .068, .008), (.134, .073, .080, .008), (.17, .074, .082, .007), (.24, .064, .071, .005), (.33, .054, .060, .002), (.383, .048, .053, 0), (.391, .038, .042, 0)], P, sh, x=sxx, sides=28)
            m.stack([(.140, .064, .070, .008), (.141, .0765, .0845, .008), (.166, .0768, .0850, .007), (.167, .064, .070, .007)], LEG, sh, x=sxx, sides=28, per=1, cap=False)
        elif kind == "strut":
            for y in (-.030, .036):
                m.stack([(.130, .0115, .0115, y + .004), (.41, .0115, .0115, y - .003)], ST, sh, x=sxx, per=1, sides=14)
            m.stack([(.100, .020, .020, .008), (.43, .020, .020, -.003)], G, sh, x=sxx, per=1, sides=16)
            m.stack([(.140, .034, .044, .008), (.146, .045, .056, .008), (.185, .045, .056, .007), (.191, .034, .044, .007)], P, sh, x=sxx, sides=26, per=2)
            m.stack([(.345, .034, .042, .001), (.350, .044, .053, .001), (.385, .044, .053, 0), (.391, .034, .042, 0)], P, sh, x=sxx, sides=26, per=2)
        elif kind == "bellows":
            m.stack([(.140, .046, .050, .008), (.147, .057, .061, .008), (.19, .060, .065, .007), (.225, .056, .060, .006), (.232, .044, .048, .006)], LEG, sh, x=sxx, sides=28)
            for i in range(7):
                m.ring((sxx, .005 - i * .0010, .246 + i * .0222), Z, .0355, .0112, G, sh, sides=24, rnd=6, tall=.9)
        elif kind == "treads":
            m.stack([(.150, .046, .050, .008), (.157, .054, .060, .008), (.21, .058, .064, .006), (.33, .058, .064, .002), (.383, .050, .055, 0), (.391, .040, .044, 0)], P, sh, x=sxx, sides=28)
            m.stack([(.262, .050, .056, .004), (.263, .0605, .0665, .004), (.292, .0605, .0665, .004), (.293, .050, .056, .004)], LEG, sh, x=sxx, sides=28, per=1, cap=False)
        # foot
        fx = sx * .102
        if kind == "treads":                                                   # a little crawler for each foot
            c0, c1, r = Vector((fx, -.112, .046)), Vector((fx, .040, .046)), .046
            path = [(c1.y + r * math.sin(a), .046 - r * math.cos(a)) for a in (math.pi * i / 10 for i in range(11))] + [(c0.y - r * math.sin(a), .046 + r * math.cos(a)) for a in (math.pi * i / 10 for i in range(11))]
            pts = []
            for i, (y, z) in enumerate(path):
                q = path[(i + 1) % len(path)]
                far = math.hypot(q[0] - y, q[1] - z)
                for j in range(max(1, round(far / .016))):
                    u = j / max(1, round(far / .016))
                    pts.append((lerp(y, q[0], u), lerp(z, q[1], u)))
            mid = sum(p[0] for p in pts) / len(pts)
            rim = lambda g: [Vector((fx + g[0], mid + (y - mid) * (1 - g[1] / .12), .046 + (z - .046) * (1 - g[1] / .046))) for y, z in pts]
            m.loops([rim(g) for g in ((-.030, .012), (-.040, .004), (-.043, 0), (.043, 0), (.040, .004), (.030, .012))], G, ft)
            for i in range(0, len(pts), 2):                                    # grips; the bottom ones end level with the floor
                y, z = pts[i]
                n = Vector((0, 0 if abs(z - .046) > .0459 else y - (c1.y if y > c1.y else c0.y), z - .046)).normalized()
                m.rbox(Vector((fx, y, z)) - n * .0012, (.082, .0075, .0030), ST, ft, .0010, Matrix((X, n.cross(X), n)).transposed().to_4x4(), seg=1)
            for s in (-1, 1):
                for y in (-.112, -.036, .040):
                    m.puck((fx + s * .043, y, .046), X, .0285 if y != -.036 else .021, .008, LEG if y != -.036 else ST, ft, .002, sides=22)
            m.stack([(.080, .030, .050, -.020), (.088, .038, .064, -.022), (.104, .034, .046, -.004), (.110, .026, .034, .004)], P, ft, x=fx, sides=28, n=2.6)
            continue
        if kind == "boots":
            m.stack([(.018, .062, .126, -.040), (.034, .066, .130, -.040), (.058, .064, .120, -.034), (.082, .056, .088, -.014), (.104, .046, .056, .004), (.110, .036, .046, .008)], P, ft, x=fx, sides=36, n=2.1)
        elif kind == "strut":
            m.stack([(.018, .050, .108, -.034), (.026, .053, .112, -.034), (.042, .050, .104, -.030), (.052, .038, .080, -.018), (.074, .032, .044, .004), (.088, .026, .036, .008)], P, ft, x=fx, sides=36, n=3.4)
        elif kind == "bellows":
            m.stack([(.018, .058, .116, -.040), (.030, .061, .119, -.040), (.056, .057, .108, -.034), (.080, .046, .078, -.012), (.094, .038, .052, .002), (.100, .028, .040, .006)], P, ft, x=fx, sides=36, n=2)
        else:
            m.stack([(.018, .056, .118, -.040), (.030, .059, .121, -.040), (.050, .057, .114, -.036), (.072, .050, .088, -.018), (.090, .040, .056, .002), (.096, .028, .040, .006)], P, ft, x=fx, sides=36, n=2.5)
        a, b, n, y = dict(boots=(.066, .130, 2.1, -.040), strut=(.053, .112, 3.4, -.034), bellows=(.061, .119, 2, -.040), shell=(.059, .121, 2.5, -.040))[kind]
        m.stack([(0, a - .007, b - .007, y), (.004, a - .002, b - .002, y), (.018, a, b, y), (.021, a - .005, b - .005, y)], G, ft, x=fx, sides=36, per=1, n=n)


# ------------------------------------------------------------------ heads
FP, FT, FG, FS, FGL, FL, FW, FM = FACE
HEADS = dict(
    maple=dict(rows=bt.HEAD, n=2.7, glass=(.100, .0525, 3.2), eye=(.060, .0155, .0205, 2), voice=(.0050, .0040, 2), hinge=1.505),
    dot=dict(rows=[(1.380, .050, .046, 0), (1.389, .088, .080, 0), (1.42, .120, .106, 0), (1.47, .136, .118, 0), (1.53, .131, .114, 0), (1.575, .104, .092, 0), (1.602, .066, .058, 0), (1.612, .030, .027, 0)], n=2,
             glass=(.092, .0560, 2.1), eye=(.047, .0190, .0205, 2), voice=(.0046, .0046, 2), hinge=1.500),
    crumb=dict(rows=[(1.392, .080, .064, 0), (1.398, .124, .090, 0), (1.42, .144, .106, 0), (1.47, .147, .109, 0), (1.53, .146, .108, 0), (1.562, .136, .098, 0), (1.574, .110, .078, 0), (1.578, .056, .040, 0)], n=4.6,
               glass=(.118, .0480, 5), eye=(.072, .0190, .0165, 3.4), voice=(.0062, .0034, 5), hinge=1.500, thin=.024),
    pim=dict(rows=[(1.378, .050, .048, 0), (1.386, .078, .074, 0), (1.41, .098, .094, 0), (1.47, .106, .102, 0), (1.55, .104, .100, 0), (1.600, .090, .086, 0), (1.618, .062, .060, 0), (1.623, .030, .028, 0)], n=2.4,
             glass=(.078, .0640, 2.8), eye=(.038, .0130, .0240, 2), voice=(.0036, .0046, 2), hinge=1.505, spread=.80),
    juno=dict(rows=[(1.378, .060, .052, 0), (1.386, .112, .092, 0), (1.41, .138, .114, 0), (1.45, .142, .118, 0), (1.51, .122, .104, 0), (1.565, .098, .084, 0), (1.594, .070, .060, 0), (1.602, .034, .030, 0)], n=2.3,
              glass=(.094, .0520, 2.6), eye=(.050, .0165, .0190, 2), voice=(.0050, .0040, 2), hinge=1.490),
    tack=dict(rows=[(1.380, .064, .054, 0), (1.387, .098, .082, 0), (1.41, .112, .096, 0), (1.46, .122, .104, 0), (1.53, .138, .112, 0), (1.575, .134, .106, 0), (1.592, .108, .084, 0), (1.598, .056, .044, 0)], n=3.2,
              glass=(.096, .0500, 3.6), eye=(.056, .0205, .0130, 3), voice=(.0055, .0030, 4), hinge=1.520),
    bess=dict(age="old", rows=[(1.386, .070, .060, 0), (1.392, .116, .094, 0), (1.41, .132, .106, 0), (1.47, .135, .109, 0), (1.54, .134, .108, 0), (1.575, .118, .094, 0), (1.590, .088, .068, 0), (1.594, .044, .034, 0)], n=3.8,
              goggles=.036, eye=(.056, .0200, .0200, 2), voice=(.0052, .0036, 5), hinge=1.500),
    otis=dict(age="old", rows=[(1.378, .060, .056, 0), (1.386, .096, .092, 0), (1.41, .116, .112, 0), (1.46, .120, .116, 0), (1.54, .120, .116, 0), (1.580, .108, .104, 0), (1.606, .072, .070, 0), (1.614, .032, .031, 0)], n=2,
              glass=(.098, .0290, 4), eye=(.050, .0170, .0125, 2.6), voice=(.0044, .0038, 2), hinge=1.500, bars=True),
)
EYE_Z = .020                                                                    # above 1.476, where the eye bones are


def head(m, name):
    h = HEADS[name]
    rows, n, H = h["rows"], h["n"], ["head"]
    m.stack(rows, FP, H, sides=50, per=4, n=n)
    on = skin_of(rows, n, 1.476, flat=True)
    ex, ew, eh, en = h["eye"]
    slim = h.get("spread", 1)
    if "goggles" in h:                                                         # older make: an eyepiece for each eye and a grille to speak through
        for sx in (-1, 1):
            c = on(sx * ex, EYE_Z, 0)
            m.puck(c + Y * .004, Y, h["goggles"], .040, FG, H, .006, sides=30)
            m.ring(c - Y * .0150, Y, h["goggles"] - .006, .0050, FS, H, sides=30)
        m.decal(on, (0, -.031), (.062, .0150), FG, H, grow=.0045, n=5, sides=32, rings=2)
        lift = .0162
    else:
        gw, gh, gn = h["glass"]
        zc = .010 if h.get("bars") else 0
        m.decal(on, (0, zc), (gw + .007, gh + .0065), FG, H, grow=.0040, n=gn, sides=46, rings=3)
        m.decal(on, (0, zc), (gw, gh), FGL, H, grow=.0065, dome=.0015, n=gn, sides=46, rings=4)
        lift = .0088
        if h.get("bars"):
            m.decal(on, (0, -.0305), (.058, .0115), FG, H, grow=.0045, n=5, sides=32, rings=2)
    for t, sx in (("L", 1), ("R", -1)):
        if "goggles" in h:
            c = on(sx * ex, EYE_Z, 0) - Y * lift
            m.tube(c, -Y, [(-.004, eh, ew), (.0005, eh, ew), (.0022, eh * .7, ew * .7), (.0028, eh * .1, ew * .1)], FL, [f"eye_{t}"], wide=Z, sides=26, per=1)
        else:
            m.decal(on, (sx * ex, EYE_Z), (ew, eh), FL, [f"eye_{t}"], grow=lift, dome=.0015, n=en, sides=40, rings=3, sink=-.0070)
        r = at_z(rows, h["hinge"])[1]
        m.puck((sx * (r + .001), 0, h["hinge"]), X, .030, .020, FG, H, .005)
        m.puck((sx * (r + .012), 0, h["hinge"]), X, .018, .010, FS, H, .003, sides=20)
    vw, vh, vn = h["voice"]
    for i, (u, w) in enumerate(VOICE):
        m.decal(on, (u * slim, w - .030), (vw, vh), FL, [f"voice_{i + 1}"], grow=.0068 if "goggles" in h or h.get("bars") else .0088, dome=.0008, n=vn, sides=14, rings=2, sink=-.0050)
    side = skin_of(rows, n, 0)
    r = at_z(rows, 1.555)
    reach, tall, loops = (r[1] + r[2]) / 2 * 1.30, h.get("thin", .030), []
    base = 1.549 if h.get("goggles") else 1.541
    for i in range(25):
        u = lerp(-reach, reach, i / 24)
        taper = 1 - .55 * abs(i / 12 - 1) ** 3
        low, high = base, base + tall * taper
        loops.append([side(u, low, .0045), side(u, low - .001, .012), side(u, low + .004, .0165), side(u, (low + high) / 2, .0165), side(u, high - .003, .014), side(u, high, .009), side(u, high - .002, .004)])
    m.loops(loops, FT if name in ("dot", "crumb", "tack", "otis") else FP, ["brow"])


def crown(rows, x, y=0.0, n=2.7):
    """Height of the top of a head at a point."""
    for z in np.arange(rows[-1][0], 1.50, -.0005):
        _, rx, ry, yc = at_z(rows, z)
        if (abs(x) / rx) ** n + (abs(y - yc) / ry) ** n <= 1:
            return float(z)
    return 1.55


def handle(m, kind, name):
    rows, n, H = HEADS[name]["rows"], HEADS[name]["n"], ["head"]
    top = rows[-1][0]
    r = min(.070, at_z(rows, top - .012)[1] * .92)
    foot = lambda x, y=0, s=.018: m.puck((x, y, crown(rows, x, y, n) - .002), Z, s, .018, FG, H, .004, sides=20)
    z0 = lambda x, y=0: crown(rows, x, y, n) - .006
    if kind == "arch":
        foot(-r), foot(r)
        m.hose([(-r, 0, z0(r)), (-r, 0, top + .012), (-r * .74, 0, top + .045), (0, 0, top + .056), (r * .74, 0, top + .045), (r, 0, top + .012), (r, 0, z0(r))], .0125, FG, H, per=5, sides=14)
        m.hose([(-r * .5, 0, top + .0523), (0, 0, top + .056), (r * .5, 0, top + .0523)], .0165, FT, H, per=5, sides=14)
    elif kind == "bar":                                                        # square, like a lunch box
        foot(-r), foot(r)
        for sx in (-1, 1):
            m.rbox((sx * r, 0, (z0(r) + top + .052) / 2), (.016, .024, top + .052 - z0(r)), FS, H, .004)
        m.tube((-r - .012, 0, top + .046), X, [(0, .010, .010), (.004, .0140, .0140), (2 * r + .020, .0140, .0140), (2 * r + .024, .010, .010)], FT, H, sides=20, per=1)
    elif kind == "hoop":                                                       # one upright ring
        m.puck((0, 0, top - .002), Z, .024, .018, FG, H, .004, sides=24)
        m.ring((0, 0, top + .038), Y, .033, .0098, FT, H, sides=32, tall=1.1)
    elif kind == "twin":                                                       # a small grip on each side
        for sx in (-1, 1):
            x = sx * r * .86
            for y in (-.036, .036):
                foot(x, y, .0125)
            h = top + .026
            m.hose([(x, -.036, z0(x, .036)), (x, -.036, h - .012), (x, -.022, h), (x, .022, h), (x, .036, h - .012), (x, .036, z0(x, .036))], .0088, FG, H, per=4, sides=12)
            m.hose([(x, -.018, h + .0008), (x, 0, h + .0012), (x, .018, h + .0008)], .0118, FT, H, per=4, sides=12)
    elif kind == "rope":                                                       # a loop of rope that has fallen over to one side
        for sx in (-1, 1):
            m.ring((sx * r * .8, 0, z0(r * .8) + .010), X, .0125, .0045, FS, H, sides=18, rnd=6)
        q = r * .8
        m.hose([(-q - .004, 0, z0(q) + .004), (-q, .004, z0(q) + .022), (-q * .6, .014, top + .026), (0, .022, top + .034), (q * .6, .014, top + .026), (q, .004, z0(q) + .022), (q + .004, 0, z0(q) + .004)], .0092, FT, H, per=5, sides=10)
    elif kind == "knob":                                                       # lifts like a kettle lid
        m.puck((0, 0, top - .001), Z, .034, .012, FG, H, .004, sides=28)
        m.stack([(top, .012, .012, 0), (top + .022, .011, .011, 0)], FS, H, per=1, sides=18)
        m.stack([(top + .018, .012, .012, 0), (top + .024, .026, .026, 0), (top + .036, .030, .030, 0), (top + .048, .022, .022, 0), (top + .052, .008, .008, 0)], FT, H, sides=26, per=3)


def extra(m, kind, name):
    h = HEADS[name]
    rows, n, H = h["rows"], h["n"], ["head"]
    x, z = at_z(rows, h["hinge"])[1] + .012, h["hinge"]
    if kind == "antenna":
        m.puck((-x, 0, z), X, .0125, .018, FG, H, .003, sides=18)
        m.hose([(-x - .004, 0, z), (-x - .006, .004, z + .06), (-x - .006, .010, z + .125), (-x - .004, .016, z + .175)], .0030, FS, H, per=4, sides=8)
        m.blob((-x - .004, .016, z + .180), (.0095, .0095, .0095), FT, H, u=14, v=10)
    elif kind == "side_lamp":
        m.rbox((x + .004, 0, z + .018), (.014, .020, .046), FG, H, .003)
        m.tube((x + .014, .024, z + .044), -Y, [(0, .010, .010), (.006, .0155, .0155), (.040, .0185, .0185), (.052, .0205, .0205), (.053, .0165, .0165)], FT, H, sides=20, per=1)
        m.puck((x + .014, -.0265, z + .044), Y, .0175, .004, FL, H, .001, sides=20)
    elif kind == "stripe":
        top = rows[-1][0]
        path = [(0, y, crown(rows, 0, y, n)) for y in np.linspace(at_z(rows, 1.55)[2] * .72, .018, 6)]
        for sx in (-1, 1):
            u0 = sx * .52 * at_z(rows, 1.43)[1]
            m.decal(skin_of(rows, n, 1.402, flat=True), (u0, 0), (.030, .0046), FM, H, grow=.0020, n=5, sides=18, rings=1)
        side = skin_of(rows, n, 1.585 if top > 1.59 else 1.566)
        rx = at_z(rows, 1.585 if top > 1.59 else 1.566)
        around = math.pi * (rx[1] + rx[2]) / 2
        m.loops([[side(around * a, w, g) for a in np.linspace(-1, 1, 41)[:-1]] for w, g in ((-.0050, -.003), (-.0045, .0022), (.0040, .0022), (.0045, -.003))], FM, H, cap=False)
    elif kind == "worn":
        rnd = np.random.RandomState(len(name) + ord(name[0]))
        side = skin_of(rows, n, 1.41, 90 if name == "bess" else -90)
        half = math.pi / 4 * (at_z(rows, 1.41)[1] + at_z(rows, 1.41)[2]) / 2
        for u, w, s in ((half * 1.25, .010, .012), (-half * 1.15, .026, .009), (-half * 1.55, -.002, .010)):
            blot(m, side, u, w, s, rnd, FW, H, .0018)
    elif kind == "mended":
        side = skin_of(rows, n, 1.560, -38)
        a, b = .026, .016
        m.decal(side, (.012, 0), (a, b), FT, H, grow=.0040, n=6, sides=26, rings=2)
        for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p, q = side(.012 + i * a * .76, j * b * .66, .0048), side(.012 + i * a * .76, j * b * .66, .05)
            m.puck(p, q - p, .0030, .0036, FS, H, .001, sides=10)


# ------------------------------------------------------------------ things to carry
def scarf(m):
    C = ["chest"]
    m.ring((0, 0, 1.314), Z, .079, .0220, WOOL, C, sides=36, tall=1.0, rnd=10)
    m.ring((0, -.006, 1.296), Z, .086, .0185, WOOL, C, sides=36, tall=.9, rnd=10)
    m.blob((.058, -.078, 1.296), (.026, .021, .024), WOOL, C, u=16, v=10)
    for dx, z1, y in ((.066, 1.130, -.158), (.092, 1.165, -.150)):
        m.loops([[Vector((dx + x, yy, z)) for x, yy in ((-.0175, y0), (.0175, y0), (.0175, y0 + .009), (-.0175, y0 + .009))] for z, y0 in ((1.290, -.100), (1.262, -.140), (1.22, y - .004), (z1, y - .002))], WOOL, C)
        for i in range(4):
            m.rbox((dx - .0130 + i * .0087, y + .003, z1 - .009), (.0045, .005, .022), WOOL, C, .0015, seg=1)


def plug(m):
    m.puck(LATCH + Y * .010, Y, .060, .030, G, ["chest"], .005)


def thruster(m):
    bt.nozzles.clear()
    pack(m, LATCH)


def cargo(m):
    C, y = ["chest"], LATCH.y
    plug(m)
    for sx in (-1, 1):
        m.hose([(sx * .100, y + .024, .985), (sx * .100, y + .024, 1.10), (sx * .100, y + .024, 1.30), (sx * .088, y + .030, 1.372)], .0080, ST, C, per=3, sides=10)
    for z in (1.010, 1.150, 1.290):
        m.tube((-.100, y + .024, z), X, [(0, .0075, .0075), (.200, .0075, .0075)], ST, C, sides=10, per=1)
    m.rbox((0, y + .056, .992), (.230, .090, .012), ST, C, .004)
    m.rbox((0, y + .100, 1.095), (.240, .125, .190), GEAR, C, .014)
    for x in (-.070, .070):
        m.rbox((x, y + .100, 1.095), (.020, .131, .196), G, C, .006)
    m.rbox((0, y + .1655, 1.120), (.050, .008, .022), ST, C, .003)
    m.tube((-.135, y + .078, 1.236), X, [(0, .020, .020), (.006, .044, .044), (.264, .044, .044), (.270, .020, .020)], CANVAS, C, sides=26, per=1)
    for x in (-.070, .070):
        m.ring((x, y + .078, 1.236), X, .0445, .0040, G, C, sides=26, rnd=6, tall=2.0)


def mast(m):
    """A folding work light that looks over the shoulder."""
    C, y = ["chest"], LATCH.y
    plug(m)
    m.rbox((0, y + .046, 1.150), (.100, .046, .110), GEAR, C, .010)
    m.hose([(.030, y + .046, 1.18), (.040, y + .060, 1.30), (.110, y + .070, 1.46), (.150, y + .060, 1.62)], .0085, ST, C, per=6, sides=10)
    m.blob((.150, y + .060, 1.625), (.015, .015, .015), G, C, u=14, v=10)
    c = Vector((.150, y + .050, 1.650))
    m.rbox(c, (.110, .046, .056), G, C, .010)
    m.rbox(c - Y * .0235, (.092, .006, .038), L, C, .002)
    m.rbox(c + Z * .031, (.116, .058, .008), GEAR, C, .003)


def planter(m):
    """Somebody has to look after the garden."""
    C, y = ["chest"], LATCH.y
    plug(m)
    b = y + .098
    m.ring((0, b, 1.150), Z, .070, .0060, ST, C, sides=30)
    for sx in (-1, 1):
        m.hose([(sx * .030, y + .022, 1.150), (sx * .044, y + .040, 1.150)], .0060, ST, C, per=2, sides=8)
    m.stack([(1.060, .040, .040, b), (1.064, .047, .047, b), (1.150, .064, .064, b), (1.182, .068, .068, b), (1.184, .062, .062, b), (1.172, .058, .058, b)], "Clay pot", C, sides=28, per=1)
    m.stack([(1.160, .058, .058, b), (1.176, .056, .056, b), (1.182, .030, .030, b)], "Soil", C, sides=24, per=1)
    for i in range(9):
        a = 2.4 * i + .5
        out, up, big = .020 + .0065 * i % .040, 1.215 + .0165 * i, .030 - .0008 * i
        c = Vector((out * math.cos(a) * 1.2, b + .010 + out * abs(math.sin(a)), up))
        m.hose([(0, b, 1.175), (c.x * .3, b + (c.y - b) * .4, lerp(1.175, up, .6)), tuple(c)], .0028, "Leaf", C, per=2, sides=6)
        lean = Vector((math.cos(a), .4 + abs(math.sin(a)) * .5, .75)).normalized()
        wide = lean.cross(Z).normalized()
        turn = Matrix((wide, lean, wide.cross(lean))).transposed().to_4x4()
        m.blob(c + lean * big * .7, (big * .55, big, .0045), "Leaf", C, turn, u=12, v=8)




# ------------------------------------------------------------------ build
ARM_KINDS, HAND_KINDS, LEG_KINDS = ["shell", "cuff", "piston", "hose"], ["three_finger", "gripper", "mitten", "driver", "lantern"], ["shell", "boots", "strut", "bellows", "treads"]
HANDLES = dict(arch=3, bar=2, hoop=2, twin=2, rope=2, knob=1.5)
EXTRAS = dict(antenna=dict(chance=.25, slot="right side"), side_lamp=dict(chance=.2, slot="left side"), stripe=dict(chance=.25, slot="paint"), worn=dict(chance=.4, slot="wear"), mended=dict(chance=.25, slot="mend"))
MARKS = dict(daisy="decal", number="decal", old_number="decal", stripes="decal", checks="decal", scuffs="wear", patched="mend")

materials()
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "tender_crew.glb"), bone_heuristic="BLENDER")
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
for o in list(bpy.data.objects):
    if o.type == "MESH":
        bpy.data.objects.remove(o)
rig.name, rig.data.pose_position = "Skeleton", "REST"
bpy.context.view_layer.update()
for b, (h, _, _) in BONES.items():
    if (rig.matrix_world @ rig.data.bones[b].head_local - Vector(h)).length > .002:
        print("PROBLEM bone moved:", b)
face_mat = face_material()
TRI, parts = {}, []


def finish(m, name, head_part=False):
    ob = m.mesh(name)
    where, partidx = m.where, m.partidx
    groups = {}
    for idx, _, bones in where:
        groups.setdefault(bones[0], []).extend(idx)
    for b, idx in groups.items():
        ob.vertex_groups.new(name=b).add(idx, 1, "REPLACE")
    if head_part:
        uv, keys = ob.data.uv_layers[0].data, list(FACE)
        for p in ob.data.polygons:
            i = keys.index(ob.data.materials[p.material_index].name)
            for li in p.loop_indices:
                uv[li].uv = ((i % 4 * 8 + 4) / 32, (i // 4 * 8 + 4) / 32)
        flat = [0] * len(ob.data.polygons)
        ob.data.polygons.foreach_set("material_index", flat)
        ob.data.materials.clear()
        ob.data.materials.append(face_mat)
    obs = [ob] + split(ob, partidx)
    for o in obs:
        if not head_part:
            select(o)
            bpy.ops.object.material_slot_remove_unused()
        o.parent, o.matrix_parent_inverse = rig, rig.matrix_world.inverted()
        o.modifiers.new("Armature", "ARMATURE").object = rig
        TRI[o.name] = sum(len(p.vertices) - 2 for p in o.data.polygons)
        parts.append(o)
    return obs


def one(name, f, *a, head_part=False):
    m = Model(DETAIL)
    f(m, *a)
    return finish(m, name, head_part)


outfits, gear = {}, {}
choices = {LEFT: ["turquoise", "navy", "coral", "marigold", "cream"], RIGHT: ["marigold", "turquoise", "moss", "cream", "coral"], LEG: ["navy", "stone", "moss", "cream", "marigold"], GEAR: ["coral", "marigold", "turquoise"],
           PATCH: ["stone", "turquoise", "cream", "marigold"], PLATES[0]: ["turquoise", "coral", "cream"], PLATES[1]: ["marigold", "cream", "moss"], PLATES[2]: ["navy", "plum", "coral"], CANVAS: ["canvas", "olive"]}
roles = {k: dict(weight=w, dyes={ROLE: c}) for k, w, c in (("command", 1, "plum"), ("science", 2, "moss"), ("operations", 2, "marigold"))}
for shape in SHAPES:
    for duty in (True,) if shape == "field" else (False, True):
        name = ("duty_" if duty and shape != "field" else "") + shape
        obs = one("Body_" + name, chassis, shape, duty)
        n = 0
        for o in obs[1:]:
            TRI.pop(o.name)
            n += 1
            o.name = o.data.name = f"Rank_{name}_{o.name.split('_')[1]}"
        outfits[name] = dict(roles=roles, rank_choices=[1, 1, 1, 2, 2, 3, 4]) if duty else {}
        outfits[name] |= dict(dyes=dict(choices, **({} if duty else {WOOL: ["coral", "marigold", "navy", "moss", "plum"]})), node="Body_" + name, ranks=n, materials=[x.name for x in obs[0].data.materials], triangles=TRI["Body_" + name])
wear = {s: [s, "duty_" + s] if s != "field" else [s] for s in SHAPES}
put = lambda name, **k: gear.__setitem__(name, dict(k, node="Gear_" + name, triangles=TRI["Gear_" + name]))
for t in "LR":
    for k in ARM_KINDS:
        one(f"Gear_arm_{k}_{t}", arm_part, k, t)
        put(f"arm_{k}_{t}", slot=f"arm_{t}")
    for k in HAND_KINDS:
        one(f"Gear_hand_{k}_{t}", hand_part, k, t)
        put(f"hand_{k}_{t}", slot=f"hand_{t}")
for k in LEG_KINDS:
    one(f"Gear_legs_{k}", legs_part, k)
    put(f"legs_{k}", slot="legs", **(dict(rolls=True) if k == "treads" else {}))
for s in SHAPES:
    others = [o for o in outfits if o not in wear[s]]
    for k, slot in MARKS.items():
        one(f"Gear_{k}_{s}", mark, k, s)
        put(f"{k}_{s}", slot=slot, not_with=others)
    if s != "field":
        one(f"Gear_belt_{s}", belt, s)
        put(f"belt_{s}", slot="belt", not_with=others)
for k, f in dict(cargo=cargo, thruster=thruster, mast=mast, planter=planter).items():
    one("Gear_" + k, f)
    put(k, slot="back")
one("Gear_scarf", scarf)
put("scarf", slot="neck", not_with=["field"] + [o for o in outfits if o.startswith("duty_")])

faces, hair, extras = {}, {k: dict(weight=w, node=f"Hair_{k}_<face>", under_helmet=True) for k, w in HANDLES.items()}, {k: dict(v, node=f"Extra_{k}_<face>") for k, v in EXTRAS.items()}
for name, h in HEADS.items():
    one("Face_" + name, head, name, head_part=True)
    faces[name] = (dict(age=h["age"]) if "age" in h else {}) | dict(node="Face_" + name, triangles=TRI["Face_" + name])
    for k in HANDLES:
        one(f"Hair_{k}_{name}", handle, k, name, head_part=True)
    for k in EXTRAS:
        one(f"Extra_{k}_{name}", extra, k, name, head_part=True)

os.makedirs(os.path.join(OUT, "colors"), exist_ok=True)
tones = {}
for paint, c in PAINTS.items():
    table = {}
    for trim in TONE_TRIM[paint] + OLD:
        im = picture("t", colors_of(paint, trim))
        im.filepath_raw, im.file_format = os.path.join(OUT, "colors", f"{paint}_{trim}.png"), "PNG"
        im.save()
        bpy.data.images.remove(im)
        table[trim] = f"colors/{paint}_{trim}.png"
    tones[paint] = dict(weight=2 if paint in ("cream", "pearl") else 1, skin_linear=list(c), hair_colors={k: 1 for k in table}, pictures=table)

even = lambda names: {n: round(1 / (len(names) - i), 3) for i, n in enumerate(names)}      # chances that come to one of them, equally often
limbs = {}
for t in "LR":
    limbs |= even([f"arm_{k}_{t}" for k in ARM_KINDS])
    limbs |= {f"hand_driver_{t}": .07, f"hand_lantern_{t}": .06} | even([f"hand_{k}_{t}" for k in HAND_KINDS[:3]])
limbs |= {"legs_treads": .22} | even([f"legs_{k}" for k in LEG_KINDS if k != "treads"])
marks = lambda c, shapes=SHAPES: {f"{k}_{s}": c[k] for s in shapes for k in c if f"{k}_{s}" in gear}
some = marks(dict(daisy=.10, number=.12, old_number=.12, stripes=.2, checks=.15, scuffs=.35, patched=.2, belt=.25))
plain = [s for s in SHAPES if s != "field"]
groups = dict(crew=dict(outfits={"duty_" + s: 1 for s in plain}, gear=limbs | marks(dict(number=.16, old_number=.18, stripes=.2, scuffs=.3, patched=.15, belt=.3), plain)),
              away_team=dict(outfits=dict(field=1), gear=limbs | dict(cargo=.4, mast=.4, thruster=.3) | marks(dict(number=.25, old_number=.3, daisy=.1, stripes=.25, checks=.3, scuffs=.5, patched=.3), ["field"])),
              civilians=dict(outfits={s: 1 for s in plain}, gear=limbs | dict(planter=.12, cargo=.12, scarf=.35) | some))
rig.data.pose_position = "POSE"
for m_ in list(bpy.data.materials):
    if not m_.users or m_.name in FACE:
        bpy.data.materials.remove(m_)
for tr in rig.animation_data.nla_tracks:
    tr.mute = False
bpy.ops.object.select_all(action="SELECT")
file = os.path.join(OUT, "tender_kit.glb")
bpy.ops.export_scene.gltf(filepath=file, export_format="GLB", use_selection=True, export_animation_mode="NLA_TRACKS", export_skins=True, export_optimize_animation_size=False)
kit = dict(species="tender", file="tender_kit.glb", build={}, height=[.94, 1.04], skin_tones=tones, old_hair_colors=OLD, faces=faces, hair=hair, face_extras=extras, outfits=outfits, gear=gear,
           dye_colors={k: list(v) for k, v in DYES.items()}, groups=groups, always_one_of=["arm_L", "arm_R", "hand_L", "hand_R", "legs"])
kit["different_heads"] = len(faces) * len(hair) * sum(len(t["pictures"]) for t in tones.values())
json.dump(kit, open(os.path.join(OUT, "kit.json"), "w", encoding="utf-8"), indent=1)
people = {g: people_roll.crew(kit, 24, 7, g) for g in groups}
json.dump(people, open(os.path.join(OUT, "people.json"), "w", encoding="utf-8"), indent=1)
most = 0
for g in groups:
    for p in people_roll.crew(kit, 400, 3, g):
        slots = [gear[k]["slot"] for k in p["gear"]]
        if sorted(s for s in slots if s in kit["always_one_of"]) != sorted(kit["always_one_of"]):
            print("PROBLEM limbs", slots)
        most = max(most, TRI["Face_" + p["face"]] + TRI[f"Hair_{p['hair']}_{p['face']}"] + sum(TRI[f"Extra_{e}_{p['face']}"] for e in p["face_extras"]) + TRI["Body_" + p["outfit"]] + sum(TRI["Gear_" + k] for k in p["gear"]))
print(f"KIT OK tenders: {len(parts)} parts, {len(faces)} heads, {len(hair)} handles, {len(outfits)} chassis, {len(gear)} limbs and gear, {os.path.getsize(file) / 1e6:.1f} MB, heaviest of 1200 rolled {most} triangles")
