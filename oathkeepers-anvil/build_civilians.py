"""Builds the three Brannoc civilians on the crew member's body and skeleton, each dressed for the life they lead.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_civilians.py -- [resident] [townsperson] [elder]

Writes civilians/brannoc_<who>.glb with the clips Mouth_Talk and Blink. Afterwards run tools/movement.py on each: the resident with
movement_resident.json, the elder with movement_elder.json, the townsperson with movement.json. render_people.py makes the pictures.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brannoc import *  # noqa: E402,F403
import build_character as people  # noqa: E402
from heads import person, put_head, save_tones  # noqa: E402

ONLY = [a for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else []
TRUNK = ["hips", "spine", "chest", "thigh_L", "thigh_R"]
SK, HR, TOPM, OVER, LEG, SHOE, TRIM, MET = range(8)                             # skin, hair, shirt or coat, layer over it, trousers, shoes, trim, brass


def mats(spec, top, over, leg, shoe, trim):
    c = [("Skin", spec["skin"], .6), ("Hair", spec["hair"], .7), top, over, leg, shoe, trim]
    return [material(n, rgb, 0, rough) for n, rgb, rough in c] + [material("Brass", (.62, .37, .13), .9, .36)]


def shape(wide=1.0, belly=0.0):
    """The shared torso, fuller or leaner below the shoulders, so the arms still fit."""
    out = []
    for z, rx, ry, yc in TORSO:
        k = 1 + (wide - 1) * min(max((1.17 - z) / .12, 0), 1)
        b = belly * math.exp(-((z - .84) / .15) ** 2)
        out.append((z, rx * k + b * .5, ry * k + b * .8, yc - b * .5))
    return out


def at(body, z, ang, grow):
    """Point on the clothed trunk; below the hip it hangs straight down."""
    p = surf(body, max(z, .66), ang, grow)
    return Vector((p.x, p.y, z))


def garment(fig, body, z0, mat, grow, flare=0.0, sides=44, folds=0.0):
    rows, n = [], 40
    for i in range(n + 1):
        z = z0 + (1.262 - z0) * i / n
        _, rx, ry, yc = section(body, max(z, .66))
        g = grow * min(1, (1.268 - z) / .03 + .3) + flare * max((.80 - z) / (.80 - z0), 0)
        rows.append([Vector(((rx + g + folds * math.cos(9 * a) * max(.80 - z, 0) / .2) * math.cos(a), yc + (ry + g + folds * math.cos(9 * a) * max(.80 - z, 0) / .2) * math.sin(a), z))
                     for a in [2 * math.pi * k / sides for k in range(sides)]])
    inner = [Vector((p.x * .90, p.y * .90, p.z + .002)) for p in rows[0]]
    fig.loops([inner] + rows, mat, TRUNK)


def sheet(fig, body, zs, half, g0, g1, mat, back=False):
    """A flat cloth panel lying on the front of the body. half(z): half its width in metres."""
    loops = []
    for z in zs:
        row, w = [], half(z)
        for g, dirn in ((g1, 1), (g0, -1)):
            for i in range(13):
                u = (-w + 2 * w * i / 12) * dirn
                row.append(at(body, z, math.radians(90 if back else -90) + u / .20, g))
        loops.append(row)
    fig.loops(loops, mat, TRUNK)


def belt(fig, body, z, tall, grow, mat, clasp=None):
    rows = []
    for dz, g in ((-tall / 2, grow - .010), (-tall / 2 + .002, grow), (tall / 2 - .002, grow), (tall / 2, grow - .010)):
        _, rx, ry, yc = section(body, z + dz)
        rows.append((z + dz, rx + g, ry + g, yc))
    fig.stack(rows, mat, ["hips", "spine"], sides=44, per=0)
    if clasp is not None:
        p = at(body, z, math.radians(-90), grow - .004)
        fig.solid(lambda bm: plate(bm, frame(p, -Y, Z), 0, 0, .052, tall + .008, .012, clasp, .004, base=0), ["hips", "spine"])


def sleeves(fig, mat, end, loose=0.0, cuff=None, bare=False):
    """end: distance from the shoulder where the cloth stops; bare shows the forearm below a rolled sleeve."""
    w0 = UPPER + FORE
    base = [(-.070, .030, .028, 0), (-.045, .062, .056, 0), (0, .083, .074, 0), (.06, .080, .072, 0), (.15, .069, .064, 0), (UPPER - .01, .064, .061, 0), (UPPER + .05, .070, .066, 0),
            (UPPER + .11, .067, .062, 0), (w0 - .045, .056, .051, 0), (w0 - .012, .054, .049, 0)]
    for tag, s in (("L", 1), ("R", -1)):
        d, o = Vector((s * ARM_DIR.x, 0, ARM_DIR.z)), Vector((s * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        arm = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
        rows = [(t, a + loose * max(t, 0) / w0, b + loose * max(t, 0) / w0) for t, a, b, _ in [section(base, -.070 + (end + .070) * i / 26) for i in range(27)]]
        e = rows[-1]
        fig.tube(o, d, rows + [(e[0] - .004, e[1] - .008, e[2] - .008)], mat, arm, sides=24, per=0)
        if cuff is not None:
            fig.tube(o, d, [(end - .030, e[1] - .004, e[2] - .004), (end - .026, e[1] + .008, e[2] + .008), (end + .002, e[1] + .008, e[2] + .008), (end + .006, e[1] - .006, e[2] - .006)], cuff, [f"forearm_{tag}"], sides=24, per=1)
        if bare:
            fig.tube(o, d, [(UPPER + .02, .052, .049), (UPPER + .07, .056, .052), (UPPER + .13, .053, .048), (w0 - .030, .042, .036), (w0 + .004, .041, .031)], SK, arm[1:], sides=20)


def legs(fig, boots=True, wide=0.0):
    for tag, s in (("L", 1), ("R", -1)):
        low = [] if boots else [(.075, .062 + wide, .068 + wide, .012), (.079, .070 + wide, .076 + wide, .012), (.16, .068 + wide, .074 + wide, .012)]
        fig.stack(low + [(.24, .068 + wide, .074 + wide, .010), (.34, .076 + wide, .080 + wide, .004), (.42, .078 + wide, .082 + wide, -.004), (.54, .092, .098, 0), (.68, .102, .112, .002), (.78, .085, .105, .002)],
                  LEG, [f"thigh_{tag}", f"shin_{tag}"], x=s * .123, sides=26)
        shoe = [(0, .060, .138, -.046), (.014, .064, .144, -.046), (.034, .064, .142, -.045), (.062, .061, .124, -.034), (.090, .058, .094, -.010)]
        shoe += [(.120, .060, .076, .010), (.180, .068, .076, .013), (.255, .079, .084, .010), (.300, .083, .087, .006), (.312, .084, .088, .006)] if boots else [(.105, .052, .064, .008), (.115, .050, .060, .010)]
        fig.stack(shoe, SHOE, [f"shin_{tag}", f"foot_{tag}"], x=s * .130, sides=30, per=3)


def collar(fig, rows, mat, sides=36):
    fig.stack(rows, mat, ["chest", "neck"], sides=sides, per=2, cap=False)


BAND = [(1.236, .120, .110, .010), (1.264, .098, .098, .014), (1.280, .089, .090, .017), (1.286, .085, .086, .017), (1.281, .080, .081, .017), (1.255, .076, .077, .017)]


def resident():
    """Runs a kitchen at Common Hearth: linen shirt with the sleeves rolled up, a long leather apron, soft shoes."""
    spec = person("ochre", {"width": .096, "depth": .103, "nose": {"size": .018}, "mouth": {"smile": 1.4, "wide": 17}, "hair": {"bun": .038, "bun_el": 14, "thick": .008, "front": 46}}, oaths=2, shelf=.94)
    fig, body = Figure(mats(spec, ("Linen shirt", (.42, .30, .19), .85), ("Leather apron", (.120, .050, .022), .62), ("Trousers", (.055, .048, .046), .84), ("Soft shoes", (.050, .026, .018), .7),
                            ("Oxblood ties", (.130, .018, .014), .8))), shape(1.02, .034)
    fig.skirt = .92
    garment(fig, body, .635, TOPM, .012)
    collar(fig, BAND, TOPM)
    zs = [.50 + (1.115 - .50) * i / 26 for i in range(27)]
    sheet(fig, body, zs, lambda z: .185 if z < .90 else .185 - .085 * min((z - .90) / .10, 1), .010, .023, OVER)
    sheet(fig, body, [.70 + .13 * i / 6 for i in range(7)], lambda z: .070, .018, .031, OVER)       # one deep pocket
    belt(fig, body, .925, .030, .026, TRIM)
    path = []
    for i in range(61):                                                         # one leather strap from the bib up round the back of the neck
        u = abs(i - 30) / 30
        k = min((1 - u) / .45, 1)
        a = 152 - 14 * k if k < 1 else 138 * u / .55                            # straight up beside the neck first, then round behind it
        path.append(surf(body, 1.100 + .152 * k, math.radians(90 + (a if i < 30 else -a)), .017 - .003 * k))
    lp = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, 60)] - path[max(i - 1, 0)]).normalized()
        out = Vector((p.x, p.y, .06)).normalized()
        side = t.cross(out).normalized()
        out = side.cross(t).normalized()
        lp.append([p + side * (.013 * math.cos(q)) + out * (.006 * math.sin(q)) for q in [2 * math.pi * k / 10 for k in range(10)]])
    fig.loops(lp, OVER, ["chest", "spine"])
    sleeves(fig, TOPM, UPPER + .070, .004, cuff=TOPM, bare=True)
    people.hands(fig, SK)
    legs(fig, boots=False)
    return fig, spec, .985


def townsperson():
    """Keeps the heat mains running in Twelve Fires: thick knee-high boots, a warm work coat, a scarf against ash and wind."""
    spec = person("rust", {"width": .087, "height": .113, "nose": {"size": .0155, "wide": 14}, "mouth": {"wide": 15, "smile": .6}, "ears": {"long": .023}, "hair": {"front": 47, "thick": .0075}}, oaths=3, shelf=1.06)
    fig, body = Figure(mats(spec, ("Felt coat", (.085, .066, .054), .92), ("Leather yoke", (.042, .030, .026), .6), ("Trousers", (.070, .038, .028), .84), ("Boots", (.020, .017, .016), .5),
                            ("Woven scarf", (.360, .120, .032), .9))), shape(.95)
    fig.skirt = .92
    garment(fig, body, .56, TOPM, .020, .022, folds=.004)
    sheet(fig, body, [.575 + (1.160 - .575) * i / 24 for i in range(25)], lambda z: .030, .012, .036, TOPM)
    for z in (.86, .97, 1.08):
        p = at(body, z, math.radians(-90), .034)
        fig.tube(p, Vector((0, -1, 0)), [(0, .010, .010), (.005, .010, .010), (.007, .007, .007)], MET, ["spine", "chest"], sides=12, per=0, wide=Vector((1, 0, 0)))
    rows = []
    for i in range(9):                                                          # leather across the shoulders, where loads are carried
        z = 1.150 + .096 * i / 8
        _, rx, ry, yc = section(body, z)
        g = .029 * min(1, (1.275 - z) / .03 + .2) - (.010 if i == 0 else 0)
        rows.append((z, rx + g, ry + g, yc))
    fig.stack(rows, OVER, ["chest"], sides=44, per=0)
    belt(fig, body, .900, .036, .031, OVER, clasp=MET)
    collar(fig, [(1.232, .140, .118, .012), (1.246, .142, .122, .013), (1.262, .122, .114, .014), (1.268, .108, .106, .015), (1.276, .116, .110, .016), (1.290, .110, .104, .017), (1.299, .093, .092, .017), (1.290, .081, .082, .017),
                 (1.262, .076, .077, .017)], TRIM)
    tail = lambda z: .034 + .004 * math.sin(40 * z)
    lp = []
    for i in range(15):                                                         # one end hanging down the front
        z = 1.005 + (1.245 - 1.005) * i / 14
        row = []
        for u, g in ((-1, .036), (-1, .047), (0, .051), (1, .047), (1, .036)):
            q = at(body, z, math.radians(-62) + u * tail(z) / .22, g - .012 * max((z - 1.20) / .045, 0))
            row.append(q)
        lp.append(row)
    lp.append([p.lerp(Vector((.050, -.080, 1.284)), .55) + Vector((0, 0, .012)) for p in lp[-1]])          # tucked into the turn round the neck
    lp.append([p.lerp(Vector((.050, -.080, 1.284)), .8) for p in lp[-1]])
    fig.loops(lp, TRIM, ["chest", "spine"])
    sleeves(fig, TOPM, UPPER + FORE - .010, .010, cuff=OVER)
    people.braid(fig, HR, TRIM)
    people.hands(fig, SK)
    legs(fig)
    return fig, spec, 1.03


def elder():
    """Tends the hearth records in a hold above the city: a long quilted house robe, a soft shawl, warm slippers."""
    spec = person("iron", {"width": .089, "nose": {"size": .0185}, "mouth": {"wide": 15, "smile": .9}, "eyes": {"h": .0100}, "hair": {"front": 60, "temple": 52, "thick": .0035}}, oaths=6, shelf=1.03, hair_color=(.36, .33, .30), lower=1.2)
    fig, body = Figure(mats(spec, ("House robe", (.150, .034, .026), .88), ("Wool shawl", (.300, .235, .175), .95), ("Trousers", (.060, .052, .048), .86), ("Slippers", (.090, .056, .036), .9),
                            ("Dark sash", (.040, .034, .034), .85))), shape(.96, .016)
    fig.skirt = .92
    garment(fig, body, .52, TOPM, .018, .020, folds=.003)
    belt(fig, body, .905, .062, .027, TRIM)
    rows = []
    for i in range(12):                                                         # shawl lying over the shoulders
        z = 1.130 + .130 * i / 11
        _, rx, ry, yc = section(body, z)
        g = .034 * min(1, (1.290 - z) / .05) - (.012 if i == 0 else 0)
        rows.append((z, rx + g + .006 * (i == 1), ry + g + .006 * (i == 1), yc))
    fig.stack(rows, OVER, ["chest"], sides=44, per=0)
    collar(fig, [(1.236, .196, .146, .010), (1.256, .186, .140, .010), (1.268, .158, .126, .012), (1.276, .122, .112, .015), (1.288, .096, .096, .017), (1.285, .083, .084, .017), (1.250, .076, .077, .017)], OVER, 44)
    sleeves(fig, TOPM, UPPER + FORE - .012, .016, cuff=TRIM)
    people.hands(fig, SK)
    legs(fig, boots=False, wide=.006)
    return fig, spec, .955


for who in ("resident", "townsperson", "elder"):
    if ONLY and who not in ONLY:
        continue
    fig, spec, size = globals()[who]()
    name = "Brannoc" + who.capitalize()
    rig, pieces = fig.build(name, size=size)
    pieces.append(put_head(rig, spec, name + "_Head", size=size))
    people.grip_empties(rig, size)
    out = f"civilians/brannoc_{who}.glb"
    export_rig(rig, out)
    save_tones(out)
    print("BUILD OK", who, "triangles", tri_count(rig), "materials", len({m.name for o in pieces for m in o.data.materials if m}), "height",
          round(max((o.matrix_world @ v.co).z for o in pieces for v in o.data.vertices), 3))
    for o in [rig, *rig.children_recursive]:
        bpy.data.objects.remove(o)
