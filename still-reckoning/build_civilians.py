"""Three Oshene who don't serve on the ship, on the crew member's skeleton and with the same head.

resident      raises children and seedlings aboard Long Proof
townsperson   walks the water channels of Evenfall and sets their gates
elder         ground glass for instruments; now listens to arguments at the Long Walk

Run: python ../tools/run_blender.py build_civilians.py [draft] [none | render names]
Writes civilians/oshene_*.glb and renders/60_civilians, 61_civilians_home.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_character as crew
import build_ship as kit
from build_character import ARM_DIR, FORE, NECK_AT, SHOULDER, TAU, TORSO, UPPER, Y, Z, Figure, mirrored, surf

scene = kit.scene
RINGS = {"resident": 3, "townsperson": 5, "elder": 8}          # one per ten years
TRUNK = ["hips", "spine", "chest", "thigh_L", "thigh_R"]
FOOT = [(0, .041, .130, -.048), (.012, .044, .135, -.048), (.030, .044, .134, -.047), (.055, .042, .116, -.036), (.080, .040, .084, -.012)]


def widen(rows, kx, ky=None, belly=0.0):
    """The same sections, broader; belly adds depth in front around the waist."""
    out = []
    for z, rx, ry, yc in rows:
        k = kit.smooth(1.66, 1.56, z)
        b = belly * math.exp(-((z - 1.16) / .16) ** 2)
        out.append((z, rx * (1 + (kx - 1) * k), ry * (1 + ((ky or kx) - 1) * k) + b / 2, yc - b / 2))
    return out


def strip(fig, rows, pts, half, g, mat, bones=TRUNK):
    """Flat band along a path of (height, degrees from the front) on a stack of sections."""
    path = [surf(rows, z, math.radians(-90 + a), 0) for z, a in pts]
    loops = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        a = math.radians(-90 + pts[i][1])
        n = Vector((math.cos(a), math.sin(a), 0))
        s = t.cross(n).normalized()
        n = s.cross(t).normalized()
        side = []
        for q in (-1, 1):                  # each edge finds the cloth again, so a wide band stays on it
            e = p + s * half * q
            side.append(surf(rows, e.z, math.atan2((e.y - .003) / .7, e.x), 0))
        loops.append([side[0] - n * .004, side[0] + n * g, side[1] + n * g, side[1] - n * .004])
    fig.loops(loops, mat, bones)


def ring_band(fig, rows, z0, z1, g, mat, bones=TRUNK, sides=64):
    fig.loops([[surf(rows, z, TAU * k / sides, q) for k in range(sides)] for z, q in ((z0, -.005), (z0 + .002, g), (z1 - .002, g), (z1, -.005))], mat, bones, cap=False)


def sleeve(fig, tag, sx, rows, mat, body=0, soft=.06):
    d, o = mirrored(ARM_DIR, sx), mirrored(SHOULDER, sx)
    fig.tube(o, d, [(-.034, .003, .003), (-.031, .013, .012), (-.022, .025, .023), (-.008, .035, .033), *rows], mat, [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"], sides=32)
    fig.melt(body, len(fig.owners) - 1, soft)
    return d, o


def shoe(fig, tag, sx, mat, top, bones=None):
    fig.stack([*FOOT, *top], mat, bones or [f"shin_{tag}", f"foot_{tag}"], x=sx * .101, sides=28)


def person(name, mats, tone, height, tweaks, lift, rings_from=.166, step=.007):
    """Finishes a figure: hands, skeleton, head with its own rings, size, and the gestures every Oshene shares."""
    fig = mats.pop("fig")
    crew.hands(fig, 0)
    rig = fig.build("Oshene_" + name)
    signs = [s for s in crew.species("oshene", tone)["head"]["signs"] if s["kind"] != "ring"]
    signs += [dict(kind="ring", mat="gold", z=rings_from + step * i, size=.0016, mirror=False) for i in range(RINGS[name])]
    rig.face(tone, {**tweaks, "signs": signs})
    rig.resize(height / crew.TOP)
    g = crew.greet(1, lift)
    rig.lift = lift
    rig.clip("Greeting", [(1, crew.stand()), (36, crew.merge(crew.greet(0, lift))), (62, g), (92, g), (112, crew.greet(0, lift)), (150, crew.stand())])
    rig.clip("Seated", [(1, crew.sit()), (41, crew.sit(1.5, 3)), (81, crew.sit()), (121, crew.sit(1.5, -4)), (161, crew.sit())])
    for t in rig.arm.animation_data.nla_tracks:                # hip drop was keyed for the crew's height
        if t.name == "Seated":
            for c in t.strips[0].action.layers[0].strips[0].channelbags[0].fcurves:
                if c.data_path.endswith("location"):
                    for k in c.keyframe_points:
                        k.co.y *= height / crew.TOP
                        k.handle_left.y *= height / crew.TOP
                        k.handle_right.y *= height / crew.TOP
    return rig


def cloth(name, color, rough=.85):
    return kit.material(name, color, 0, rough)


def skin():
    return kit.material("Oshene skin", (.5, .44, .68), 0, .6)


def resident(tone="light"):
    """Indoor clothes: a sleeveless work tunic over a knitted shirt with the sleeves pushed up, wide trousers, soft shoes."""
    fig = Figure([skin(), cloth("Moss tunic", (.105, .125, .070)), cloth("Oat knit", (.50, .43, .32)), cloth("Wide trousers", (.17, .135, .105)), cloth("Felt shoes", (.30, .17, .10)), cloth("Rust sash", (.33, .115, .055))])
    rows = [(.78, .205, .158, .004), (.86, .200, .152, .004), *widen([r for r in TORSO if r[0] > .90], 1.09, 1.12, .022)]
    fig.stack(rows, 1, TRUNK, sides=56, per=5)
    crew.collar(fig, 2, base=1.662, height=.024, dip=.005, r0=.050, r1=.043)
    for tag, sx in (("L", 1), ("R", -1)):
        d, o = sleeve(fig, tag, sx, [(.015, .044, .042), (.06, .049, .046), (.16, .048, .045), (.28, .047, .044), (.335, .047, .045), (.42, .047, .044), (.455, .045, .042), (.460, .036, .034)], 2, soft=.022)
        fig.tube(o + d * .432, d, [(0, .044, .042), (.004, .050, .047), (.022, .050, .047), (.026, .044, .042)], 2, [f"forearm_{tag}"], sides=32, per=1)       # pushed-up cuff
        fig.tube(o, d, [(.40, .030, .028), (.46, .034, .031), (.55, .030, .027), (.62, .025, .022), (.67, .023, .019)], 0, [f"forearm_{tag}"], sides=24)
        fig.stack([(.115, .068, .078, .004), (.125, .072, .083, .004), (.30, .072, .080, .003), (.46, .068, .074, .001), (.58, .066, .070, -.002), (.72, .070, .074, 0), (.86, .070, .078, .001)], 3, [f"thigh_{tag}", f"shin_{tag}"], x=sx * .098, sides=28)
        shoe(fig, tag, sx, 4, [(.110, .041, .058, .008), (.150, .042, .050, .011)])
    ring_band(fig, rows, 1.135, 1.185, .007, 5)
    strip(fig, rows, [(z, 20 - 3 * (1.14 - z) / .2) for z in kit.span(1.145, .93, 8)], .017, .006, 5)                   # tail of the sash
    for a in (-36, 44):                    # two deep pockets, always holding something
        strip(fig, rows, [(z, a) for z in kit.span(1.035, .895, 6)], .050, .008, 1)
    return person("resident", {"fig": fig}, tone, 1.93, {"width": .0765, "mouth": dict(el=-28, wide=8.6, smile=1.5, lips=.0015), "jaw": .63}, .010)


def townsperson(tone="dark"):
    """Dressed for dust and a low sun: a wrapped coat, a deep neck cloth, bound shins and a bag for the gate keys."""
    fig = Figure([skin(), cloth("Rust coat", (.250, .098, .050)), cloth("Sand cloth", (.56, .43, .27)), cloth("Dark trousers", (.060, .050, .046)), cloth("Hide", (.115, .062, .034), .6), crew.crew_materials()[crew.GOLD]])
    rows = [(.72, .208, .165, .004), (.82, .194, .152, .004), *widen([r for r in TORSO if r[0] > .90], 1.02, 1.06)]
    fig.stack(rows, 1, TRUNK, sides=56, per=5)
    for tag, sx in (("L", 1), ("R", -1)):
        d, o = sleeve(fig, tag, sx, [(.015, .043, .041), (.06, .049, .046), (.16, .050, .047), (.28, .050, .047), (.335, .051, .049), (.42, .048, .046), (.55, .045, .042), (.630, .043, .039), (.634, .036, .032)], 1)
        fig.tube(o + d * .585, d, [(0, .040, .037), (.003, .0480, .0445), (.040, .0470, .0430), (.043, .038, .034)], 2, [f"forearm_{tag}"], sides=32, per=1)
        fig.stack([(.28, .042, .046, .010), (.385, .0455, .050, .008), (.44, .052, .057, .004), (.58, .055, .060, -.002), (.72, .063, .068, 0), (.83, .062, .070, .001)], 3, [f"thigh_{tag}", f"shin_{tag}"], x=sx * .0985, sides=24)
        wraps = [(.105 + i * .013, .043 + .010 * i / 21 + (.0025 if i % 2 else 0), .056 - .004 * (i < 2) + .004 * i / 21 + (.0025 if i % 2 else 0), .009) for i in range(22)]
        fig.stack([(.09, .036, .050, .006), *wraps, (.386, .046, .050, .007)], 2, [f"shin_{tag}", f"foot_{tag}"], x=sx * .101, sides=26, per=1)
        shoe(fig, tag, sx, 4, [(.112, .047, .063, .007), (.128, .046, .060, .008), (.130, .036, .046, .009)])
    front = [(1.585 - .50 * t, -26 + 74 * t) for t in kit.span(0, 1, 16)]
    strip(fig, rows, front, .022, .007, 2)                                                    # the coat's crossed edge
    strip(fig, rows, [(1.085 - .355 * t, 48 + 2 * t) for t in kit.span(0, 1, 12)], .014, .006, 2)
    ring_band(fig, rows, 1.055, 1.105, .010, 4)
    wave = lambda a: 3.0 * math.sin(3 * a + .6) + 2.0 * math.sin(5 * a)
    low = lambda a: 44 - 9 * abs(math.sin(a)) - (12 if math.sin(a) < 0 else 4) * math.sin(a) ** 2
    fold = lambda t: lambda a: (low(a) + wave(a) * (1 - t) + (80 - low(a)) * t, .013 + .015 * math.sin(math.pi * min(1, t * 1.15)) + .005 * math.sin(3 * TAU * t + 2 * a))
    fig.drape([0, 1, 6], (0, .008, 1.50), [lambda a: (low(a) + wave(a) + .8, -.003), *[fold(t) for t in kit.span(0, .86, 14)]], 2)
    crew.collar(fig, 2, base=1.654, height=.036, dip=.007, r0=.074, r1=.045)

    def bag(bm):
        p = surf(rows, .97, math.radians(-90 + 118), .040)
        m = Matrix.Translation(p) @ Matrix.Rotation(math.radians(28), 4, "Z")
        kit.box(bm, (-.030, -.085, -.085), (.030, .085, .075), 4, m)
        kit.box(bm, (-.034, -.089, -.010), (.036, .089, .080), 4, m)
        kit.box(bm, (.034, -.014, -.022), (.041, .014, .006), 5, m)
    fig.hard(bag, ["hips"])
    strip(fig, rows, [(1.090 - .06 * t, 118) for t in kit.span(0, 1, 4)], .020, .013, 4)
    return person("townsperson", {"fig": fig}, tone, 2.08, {"width": .069, "jaw": .57, "mouth": dict(el=-28, wide=8, smile=.4, lips=.0014)}, .010)


def elder(tone="mid"):
    """A long undyed robe and a heavy shawl. Sixty years over a grinding wheel have bent the back a little."""
    fig = Figure([skin(), cloth("Undyed robe", (.44, .385, .30)), cloth("Night-blue shawl", (.045, .055, .100), .9), cloth("Pale trim", (.62, .56, .46)), cloth("House boots", (.075, .055, .045))])
    robe = TRUNK + ["shin_L", "shin_R"]
    rows = [(.17, .205, .178, .010), (.30, .202, .172, .009), (.46, .198, .164, .007), (.60, .193, .156, .006), (.75, .186, .147, .005), *widen([r for r in TORSO if r[0] > .90], .99, 1.04, .018)]
    fig.stack(rows, 1, robe, sides=56, per=5)
    for tag, sx in (("L", 1), ("R", -1)):
        sleeve(fig, tag, sx, [(.015, .042, .040), (.06, .047, .044), (.16, .048, .045), (.28, .048, .045), (.335, .049, .047), (.42, .048, .046), (.55, .047, .044), (.640, .048, .043), (.644, .038, .033)], 1)
        shoe(fig, tag, sx, 4, [(.110, .041, .058, .008), (.18, .044, .051, .012), (.24, .046, .052, .010)])
        d, o = mirrored(ARM_DIR, sx), mirrored(SHOULDER, sx)
        fig.tube(o + d * .612, d, [(0, .043, .039), (.003, .0510, .0465), (.024, .0515, .0465), (.027, .042, .037)], 3, [f"forearm_{tag}"], sides=32, per=1)
    ring_band(fig, rows, .185, .215, .004, 3, robe)
    low = lambda a: 40 - 14 * abs(math.sin(a)) ** 2 - (34 if math.sin(a) < 0 else 26) * math.sin(a) ** 2
    ply = lambda t: lambda a: (low(a) + (78 - low(a)) * t, .012 + .006 * math.sin(math.pi * t) + .0022 * math.sin(14 * a) * (1 - t))
    fig.drape([0, 1, 4], (0, .008, 1.50), [lambda a: (low(a) + .8, -.003), *[ply(t) for t in kit.span(0, .97, 16)]], 2, 72)
    crew.collar(fig, 2, base=1.656, height=.034, dip=.006, r0=.070, r1=.043)
    return person("elder", {"fig": fig}, tone, 1.97, {"width": .070, "jaw": .56, "eyes": dict(az=27, el=-1, w=.0125, h=.0165, iris=.99, open_up=24),
                                                    "mouth": dict(el=-28, wide=8.4, smile=.2, lips=.0011)}, .010, step=.0062)


MOVES = {"resident": dict(energy=.75, stride=.94, cadence=.94, gesture_size=.85, seat_height=.45),
         "townsperson": dict(energy=.6, stride=1.0, cadence=.90, seat_height=.48),
         "elder": dict(energy=.35, stride=.62, cadence=.74, run_stride=.55, run_cadence=.75, stoop=11, head_pitch=-6, arm_swing=.3, gesture_size=.5, seat_height=.46)}


def nursery():
    """A seedling room aboard Long Proof, for the picture only. Origin on the floor; the windows are toward -Y."""
    from build_ship import CHAR, COMP, DRIVE, GOLD, HULL, MATS, beam, box, finish, lathe
    MATS += [cloth("Room wall", (.42, .385, .335), .8), cloth("Warm floor", (.15, .115, .085), .6), cloth("Soil", (.030, .020, .013), .95), cloth("Leaf", (.085, .19, .045), .7), cloth("Young leaf", (.20, .30, .07), .7), cloth("Clay", (.36, .17, .09), .8)]
    WALL, WOOD, SOIL, LEAF, YOUNG, CLAY = range(len(MATS) - 6, len(MATS))
    root = kit.empty("Nursery", None)
    W, F, B, H = 3.3, -2.3, 2.6, 3.0
    slots = ((-1.05, .62), (.35, .62))     # center, half width: two tall windows, one a little shorter, as on every hull of the Order
    tops = (2.62, 2.40)
    bm = bmesh.new()
    box(bm, (-W, F - .3, -.1), (W, B, 0), WOOD)
    for i in range(1, 8):
        box(bm, (-W + i * .825 - .004, F, 0), (-W + i * .825 + .004, B, .002), CHAR)
    box(bm, (-W - .3, F - .6, H), (W + .3, B + .3, H + .3), HULL)
    for s in (-1, 1):
        box(bm, (s * W, F - .5, -.2), (s * (W + .3), B + .3, H + .1), WALL)
    box(bm, (-W, B, 0), (W, B + .1, H), WALL)
    edge = -W
    for (x, w), top in zip(slots, tops):
        box(bm, (edge, F - .35, 0), (x - w, F, H), WALL)
        box(bm, (x - w, F - .35, top), (x + w, F, H), WALL)
        box(bm, (x - w, F - .35, 0), (x + w, F, .62), WALL)
        edge = x + w
    box(bm, (edge, F - .35, 0), (W + .1, F, H + .1), WALL)
    box(bm, (-W - .1, F - .34, H - .2), (W + .1, F - .01, H + .1), WALL)
    for i in range(3):                     # ribs of the ceiling, with a strip of ivory light between them
        y = -1.5 + i * 1.5
        box(bm, (-W, y - .07, H - .10), (W, y + .07, H), COMP)
    for y in (-.75, .75):
        box(bm, (-2.6, y - .05, H - .03), (2.6, y + .05, H - .004), DRIVE)
    finish(bm, "NurseryWalls", root, bevel=.008)
    bm = bmesh.new()
    for (x, w), top in zip(slots, tops):
        for s in (-1, 1):
            box(bm, (x + s * w, F - .33, .62), (x + s * (w - .05), F + .03, top), COMP)
            box(bm, (x + s * (w - .05), F - .02, .67), (x + s * (w - .062), F + .034, top - .05), GOLD)
        box(bm, (x - w, F - .33, .62), (x + w, F + .10, .67), COMP)
        box(bm, (x - w, F - .33, top - .05), (x + w, F + .03, top), COMP)
    finish(bm, "NurseryFrames", root, bevel=.006)
    bm = bmesh.new()                       # raised beds: one along the right wall, one free in the room
    leaves = bmesh.new()
    import random
    rnd = random.Random(7)

    def bed(x0, x1, y0, y1, z, rows, cols, tall):
        box(bm, (x0, y0, z - .20), (x1, y1, z - .16), COMP)
        for a, b in (((x0, y0), (x1, y0 + .03)), ((x0, y1 - .03), (x1, y1)), ((x0, y0), (x0 + .03, y1)), ((x1 - .03, y0), (x1, y1))):
            box(bm, (*a, z - .20), (*b, z), HULL)
        box(bm, (x0 + .03, y0 + .03, z - .16), (x1 - .03, y1 - .03, z - .03), SOIL)
        for x in (x0 + .12, x1 - .12):
            for y in (y0 + .10, y1 - .10):
                box(bm, (x - .025, y - .025, 0), (x + .025, y + .025, z - .20), COMP)
        for i in range(rows):
            for j in range(cols):
                p = Vector((x0 + .12 + (x1 - x0 - .24) * i / max(rows - 1, 1), y0 + .11 + (y1 - y0 - .22) * j / max(cols - 1, 1), z - .035))
                h = tall * (.55 + .45 * i / max(rows - 1, 1)) * rnd.uniform(.85, 1.15)
                tip = p + Vector((rnd.uniform(-.01, .01), rnd.uniform(-.01, .01), h))
                beam(leaves, p, tip, .006, YOUNG)
                for k in range(2 + int(h / .06)):
                    t = .35 + .65 * k / (1 + int(h / .06))
                    a = k * 2.4 + i + j
                    c = p.lerp(tip, t)
                    size = (.028 + .10 * h) * (1.15 - .5 * t)
                    out = Vector((math.cos(a), math.sin(a), .45))
                    side = Vector((-math.sin(a), math.cos(a), 0)) * size * .34
                    mid = c + out * size * .55
                    end = c + out * size - Vector((0, 0, size * .25))
                    vs = [leaves.verts.new(q) for q in (c, mid - side, end, mid + side, mid - Vector((0, 0, size * .10)))]
                    for q in ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)):
                        f = leaves.faces.new([vs[u] for u in q])
                        f.material_index = YOUNG if rnd.random() < .35 else LEAF
    bed(1.55, 3.15, -2.05, -1.45, .86, 7, 3, .16)
    bed(2.50, 3.20, -1.10, 1.30, .86, 3, 9, .24)
    bed(-1.75, -.15, -1.55, -.95, .82, 9, 4, .11)
    for x, y, r, h in ((1.75, -.62, .15, .30), (-2.85, -1.75, .20, .42)):            # clay tubs with one bigger plant each
        lathe(bm, (x, y, 0), (x, y, h), [(0, r * .72, CLAY), (h * .85, r, CLAY), (h * .87, r * 1.10, CLAY), (h, r * 1.10, SOIL), (h - .02, .01, SOIL)], None, 24)
        for k in range(22):
            a, e = k * 2.4, .35 + .022 * k
            stem = Vector((x, y, h))
            c = stem + Vector((math.cos(a) * .05, math.sin(a) * .05, .18 + .028 * k * h / .3))
            beam(leaves, stem, c, .008, LEAF)
            out = Vector((math.cos(a), math.sin(a), e))
            side, size = Vector((-math.sin(a), math.cos(a), 0)) * .040, .20
            vs = [leaves.verts.new(q) for q in (c, c + out * size * .5 - side, c + out * size - Vector((0, 0, .07)), c + out * size * .5 + side)]
            for q in ((0, 1, 2), (0, 2, 3)):
                f = leaves.faces.new([vs[u] for u in q])
                f.material_index = LEAF
    for i, (z, w) in enumerate(((.42, .36), (.45, .30))):                            # a child's low table with counting blocks
        box(bm, (-3.0 + .02 * i, .15 + .02 * i, z - .04), (-2.1 - .02 * i, .95 - .02 * i, z), COMP if i == 0 else HULL)
    for x in (-2.92, -2.18):
        box(bm, (x - .03, .25, 0), (x + .03, .85, .40), COMP)
    for i, (x, y, n) in enumerate(((-2.75, .40, 3), (-2.60, .62, 2), (-2.42, .45, 1), (-2.35, .72, 1))):
        for k in range(n):
            box(bm, (x - .035, y - .035, .45 + k * .07), (x + .035, y + .035, .518 + k * .07), (CLAY, GOLD, WALL)[(i + k) % 3])
    lathe(bm, (-.40, -1.18, .79), (-.40, -1.18, 1.0), [(0, .055, GOLD), (.12, .060, GOLD), (.13, .02, GOLD), (.17, .018, GOLD), (.175, .004, GOLD)], None, 24)    # water flask
    finish(bm, "NurseryFurniture", root, bevel=.005)
    finish(leaves, "NurseryPlants", root)


def home(rig):
    """The resident at work, with the ship in its berth outside."""
    for o in list(bpy.data.objects):
        if o.type in ("LIGHT", "CAMERA") or o.name.startswith("StudioFloor"):
            bpy.data.objects.remove(o)
    cam = kit.space_scene()
    cam.data.clip_start = .05
    nursery()
    import build_station as station
    ship, parts = station.visitors()["still_reckoning"]
    ship.matrix_world = Matrix.Translation((-92, -471, 6)) @ Matrix.Rotation(math.radians(98), 4, "Z")
    for o in bpy.data.objects:
        if o.name.startswith("SmallProof") or (o.parent is None and o.type == "EMPTY" and "Proof" in o.name):
            for q in (o, *o.children_recursive):
                q.hide_render = True
    kit.sun("BerthLight", (.45, -1, -.35), 3.2, (1, .90, .76))
    for x, y, e in ((-1.6, .2, 75), (1.4, .4, 75), (0, 1.8, 50), (-.4, -1.2, 35)):
        crew.area((x, y, 2.86), e, 1.1, (1, .90, .76), (x, y, 0))
    k = 1.93 / crew.TOP
    pose = crew.stand(0, 0)
    pose["turns"].update({"chest": [(crew.X, 9)], "neck": [(crew.X, 7)], "head": [(crew.X, 8), (Z, -16)], **crew.grip("R", .35)})
    pose["aims"] = {}
    for tag, sx, x, y, z in (("L", 1, .25, -.42, 1.02), ("R", -1, -.17, -.42, 1.06)):
        up, fore = crew.reach(sx, (x, y, z / k), (sx * .7, .4, -.4))
        pose["aims"].update({f"upper_arm_{tag}": up, f"forearm_{tag}": fore, f"hand_{tag}": (Vector((-sx * .12, -.9, -.42)), Vector((-sx * .35, .3, -.9)))})
    rig.show()
    rig.pose(0, **pose)
    rig.mouth(smile=.5)
    rig.arm.location, rig.arm.rotation_euler = (-.62, -1.86, 0), (0, 0, math.pi)
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    at, to = Vector((1.05, 1.75, 1.66)), Vector((-.52, -1.5, 1.22))
    cam.location, cam.data.lens = at, 24
    cam.rotation_euler = (to - at).to_track_quat("-Z", "Y").to_euler()
    kit.shoot("61_civilians_home")


def main():
    os.makedirs(os.path.join(kit.HERE, "civilians"), exist_ok=True)
    rigs = {}
    for name, make in (("resident", resident), ("townsperson", townsperson), ("elder", elder)):
        rig = rigs[name] = make()
        path = os.path.join("civilians", f"oshene_{name}.glb")
        print("BUILD", name, "triangles", kit.triangles(rig.bodies), "tallest", round(max(v.co.z for b in rig.bodies for v in b.data.vertices), 3))
        crew.export_figure(rig, path, 161)
        crew.add_movement(path, {**crew.MOVEMENT, **MOVES[name]})
        rig.show()
    print("BUILD OK")
    if "test_greet" in kit.VIEWS:
        cam = crew.studio(center=(0, 0, 1.1), size=(1600, 900))
        for i, rig in enumerate(rigs.values()):
            rig.pose(0, **crew.greet(1, rig.lift))
            rig.arm.location = (-.85 + .85 * i, 0, 0)
        for i, (az, el) in enumerate(((0, 5), (0, 60))):
            kit.aim(cam, az, el, 4.2, (0, 0, 1.30))
            kit.shoot(f"test_greet_{i}")
    if not kit.VIEWS or "60_civilians" in kit.VIEWS:
        line_up(rigs)
    if not kit.VIEWS or "61_civilians_home" in kit.VIEWS:
        for name, rig in rigs.items():
            for o in (rig.arm, *rig.arm.children_recursive):
                o.hide_render = name != "resident"
        home(rigs["resident"])


def line_up(rigs):
    rigs["crew"] = crew.make_oshene()
    rigs["crew"].show()
    cam = crew.studio(center=(0, 0, 1.1), size=(1600, 900))
    for name, x, turn, pose in (("elder", -1.26, 12, crew.greet(.5, .010)), ("resident", -.42, 5, crew.stand(0, 4)), ("townsperson", .42, -4, crew.stand(0, -5)), ("crew", 1.26, -10, crew.stand())):
        rigs[name].pose(0, **pose)
        rigs[name].arm.location, rigs[name].arm.rotation_euler = (x, 0, 0), (0, 0, math.radians(turn))
    kit.aim(cam, 0, 3, 7.9, (0, 0, 1.04))
    kit.shoot("60_civilians")


if __name__ == "__main__":
    main()
