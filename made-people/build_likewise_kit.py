"""Builds the clothes and gear that people-kit-likewise/spec.json puts together.

    python ..\\tools\\run_blender.py build_likewise_kit.py [uniform cardigan tunic dungarees field gear]
Writes raw/kit_<name>.glb. Then: python fit_likewise_kit.py (skirts and soles), and tools\\people_kit.py with the spec.
Every outfit stands on the crew member's skeleton. The wrist light is a clear film over the skin, so it suits any skin tone.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_likewise as bl
from build_likewise import *

DETAIL = dict(cardigan=.40, dungarees=.54, field=.50, backpack=.40, pouches=.50)


def film():
    """The light under the skin: green, and clear where there is none."""
    m = material("Wrist light", MINT, 0, .6, 1.15, .5)
    im = bpy.data.images.new("wrist_film", 4, 128, alpha=True)
    px = np.ones((128, 4, 4), np.float32)
    d = (np.arange(128) + .5) / 128 * 2 - 1
    px[..., :3] = (.02, .33, .17)
    px[..., 3] = np.clip(.97 * np.exp(-(d / .12) ** 4) + .42 * (np.exp(-(d / .38) ** 2) - math.exp(-(1 / .38) ** 2)), 0, .94)[:, None]
    im.pixels.foreach_set(px.ravel())
    im.pack()
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = im
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"]), nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])


def forearm(m, d, o, t, skin="Skin", start=.36):
    row = lambda q, g=0: (q, lerp(.0335, .0245, smooth((q - .36) / .18)) + g, lerp(.0305, .0205, smooth((q - .36) / .18)) + g)
    a, b = WRIST - LIT, WRIST + LIT
    m.tube(o, d, [row(lerp(start, b, i / 12)) for i in range(13)], "Skin", [f"forearm_{t}"], sides=20, per=1, cap=False)
    m.tube(o, d, [row(lerp(a, b, i / 8), .0007) for i in range(9)], "Wrist light", [f"forearm_{t}"], sides=20, per=1, cap=False)
    m.blob(o + d * b, (.016, .0244, .0204), "Skin", [f"forearm_{t}"], Matrix((d, Y, d.cross(Y))).transposed().to_4x4(), u=20, v=10)


bl.forearm = forearm
CLOTH = {"Mist cloth": (.235, .36, .45), "Sand cloth": (.56, .46, .33), "Yoke cloth": (.56, .46, .33), "Slate cloth": (.052, .062, .080), "Deep blue": (.032, .070, .125),
         "Rose knit": (.46, .150, .115), "Rose band": (.36, .105, .082), "Cream cloth": (.68, .60, .47), "Indigo cloth": (.050, .070, .150), "Tan leather": (.28, .135, .062),
         "Tunic linen": (.30, .36, .24), "Sash": (.50, .27, .06), "Trousers": (.11, .075, .06), "Denim": (.055, .095, .19), "Shirt": (.62, .50, .34),
         "Vest canvas": (.42, .30, .17), "Gear canvas": (.20, .19, .13), "Hat straw": (.55, .40, .20)}
ANG = lambda k, n: 2 * math.pi * k / n


def ring(m, rows, z0, z1, g, mat, b, n=44, sink=-.004):
    m.loops([[surf(rows, z, ANG(k, n), q) for k in range(n)] for z, q in ((z0, sink), (z0 + .001, g), (z1 - .001, g), (z1, sink))], mat, b, cap=False)


def arms(m, end, mat, cuff, start, roll=0.0, grow=0.0):
    for t, sx in (("L", 1), ("R", -1)):
        d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        sleeve(m, d, o, t, end, mat, cuff, roll, grow)
        forearm(m, d, o, t, start=start)
        hand(m, d, o, t)
        yield t, sx, d, o


def over(rows, x, z0, z1, n=30):
    """A strap's path at x from the middle: up the front to the shoulder and down the back, for strip()."""
    top = next(z for z in np.arange(1.50, 1.35, -.001) if at_z(rows, z)[1] > abs(x) * 1.004)
    side = lambda z: math.degrees(math.asin(min(abs(x) / at_z(rows, z)[1], 1)))
    ease_ = [math.sin(math.pi / 2 * i / n) for i in range(n + 1)]
    path = [(side(lerp(z0, top, e)), lerp(z0, top, e)) for e in ease_]
    path[-1] = (90, top)
    path += [(180 - side(lerp(z1, top, e)), lerp(z1, top, e)) for e in reversed(ease_[:-1])]
    return [(a if x > 0 else -a, z) for a, z in path]


def uniform(m):
    bl.crew(m)
    m.bm.faces.ensure_lookup_table()
    for f in m.bm.faces:                                                         # the yoke tells the wearer's job
        if f.material_index == SLOT["Sand cloth"] and f.calc_center_median().z > 1.38:
            f.material_index = SLOT["Yoke cloth"]
    ranks(m, JACKET, 1.318)


def ranks(m, rows, z, first=26, step=4.2):
    for i in range(4):
        a = first + i * step
        strip(m, rows, [(a, z - .0095 + .019 * k / 6) for k in range(7)], .0030, "Champagne", ["chest"], .0028, .003, f"RankBar_{i + 1}")


TUNIC = [(.835, .222, .166, .006), (.875, .214, .160, .005), (.93, .203, .150, .004), (1.02, .181, .133, .002), (1.09, .166, .120, 0), (1.15, .166, .119, 0), (1.22, .172, .122, -.002), (1.32, .184, .127, -.002),
         (1.40, .184, .117, .002), (1.445, .158, .096, .008), (1.485, .092, .073, .012), (1.505, .062, .062, .012)]


def tunic(m):
    T, S = "Tunic linen", "Sash"
    m.stack(TUNIC, T, SKIRT, sides=52, per=4)
    ring(m, TUNIC, .834, .860, .0030, S, SKIRT, 52)
    ring(m, TUNIC, 1.062, 1.118, .0050, S, ["spine"], 52)
    m.blob(surf(TUNIC, 1.09, math.radians(-90 + 38), .006), (.019, .013, .021), S, ["spine"])
    for a, w in ((36, 0), (41, .012)):                                           # the two ends of the sash
        strip(m, TUNIC, [(a + 3 * i / 14, 1.085 - (.17 + w) * i / 14) for i in range(15)], .0125, S, SKIRT, .0055)
    collar(m, S, .0615, 1.486, 1.520, .012, .001)
    strip(m, TUNIC, [(0, 1.485 - .115 * i / 12) for i in range(13)], .0075, S, ["chest"], .0030)
    for _ in arms(m, .355, T, S, .28, 0, .007):
        t, sx, d, o = _
        legs(m, sx, t, [(.070, .050, .060, .014), (.20, .052, .060, .010), (.40, .058, .064, .004), (.51, .060, .066, -.002), (.65, .070, .078, 0), (.80, .076, .090, .002), (.95, .058, .084, .002)], "Trousers", "Tan leather", "Cream cloth")
    pelvis(m, "Trousers", -.002)


SEAT = [(.846, .100, .072, .010), (.856, .148, .106, .008), (.885, .186, .134, .005), (.93, .190, .140, .004), (.99, .181, .133, .002), (1.05, .170, .125, 0), (1.085, .167, .121, 0)]
SHIRT = [(.99, .168, .121, .002)] + TOP[3:]


def dungarees(m):
    D, S, K = "Denim", "Shirt", "Champagne"
    m.stack(SHIRT, S, ["hips", "spine", "chest"], sides=44, per=3)
    m.stack(SEAT, D, ["hips", "spine"], sides=44, per=3, cap=False)
    m.stack([(.850, .10, .072, .010), (.8465, .100, .072, .010)], D, ["hips"], sides=44, per=1)
    collar(m, S, .0615, 1.488, 1.516, .010, .001)
    F = lambda z: [r[1:] for r in [at_z(SHIRT, z)]][0]
    wide = lambda z: float(np.interp(z, [1.07, 1.12, 1.24, 1.29], [44, 36, 29, 27]))
    for side in (0, 180):                                                        # bib, and a lower panel at the back
        top = 1.292 if not side else 1.20
        rows, n = [], 18
        for i in range(13):
            z = lerp(1.068, top, i / 12)
            a = [math.radians(-90 + side + lerp(-wide(z), wide(z), k / n)) for k in range(n + 1)]
            rows.append([surf(SHIRT, z, q, .0065) for q in a] + [surf(SHIRT, z, q, -.002) for q in reversed(a)])
        m.loops(rows, D, ["spine", "chest"])
        strip(m, SHIRT, [(side + lerp(-wide(top), wide(top), k / 14), top - .010) for k in range(15)], .0085, D, ["chest"], .0088)
    ring(m, SEAT, 1.056, 1.086, .0035, D, ["spine"], sink=-.006)
    x = .076
    for sx in (-1, 1):
        strip(m, SHIRT, over(SHIRT, sx * x, 1.262, 1.185), .0125, D, ["chest"], .0095)
        a = math.degrees(math.asin(x / F(1.272)[0]))
        m.puck(surf(SHIRT, 1.272, math.radians(-90 + sx * a), .0100), surf(SHIRT, 1.272, math.radians(-90 + sx * a), .1) - surf(SHIRT, 1.272, math.radians(-90 + sx * a)), .0080, .005, K, ["chest"], .0015, sides=16)
    pocket = [[surf(SHIRT, z, math.radians(-90 + lerp(-w, w, k / 8)), g) for k in range(9)] + [surf(SHIRT, z, math.radians(-90 + lerp(w, -w, k / 8)), .004) for k in range(9)] for z, w, g in ((1.128, 10, .0105), (1.136, 14, .0115), (1.205, 14, .0115), (1.212, 14, .0105))]
    m.loops(pocket, D, ["spine", "chest"])
    for t, sx, d, o in arms(m, .395, S, S, .33, .0080, .002):
        legs(m, sx, t, [(.120, .076, .084, .008), (.20, .076, .084, .008), (.40, .075, .082, .003), (.51, .076, .083, -.002), (.65, .082, .091, 0), (.80, .086, .101, .002), (.95, .062, .090, .002)], D, "Tan leather", "Cream cloth")
        m.ring((sx * .104, .008, .132), Z, .0745, .0055, D, [f"shin_{t}"], squash=1.10, sides=26, tall=2.6)


VEST = [(.862, .206, .150, .005), (.93, .204, .150, .004), (1.02, .186, .140, .002), (1.10, .176, .131, 0), (1.20, .184, .134, -.001), (1.32, .200, .142, -.001), (1.39, .202, .134, .002),
        (1.435, .174, .110, .008), (1.472, .116, .090, .012), (1.490, .088, .082, .012)]


def quilted(rows, start=.862, step=.074, deep=.010):
    """Soft padded rolls all the way up."""
    out, z = [], rows[0][0]
    while z <= rows[-1][0] + 1e-6:
        r = at_z(rows, z)
        u = ((z - start) / step) % 1
        g = deep * (math.sin(math.pi * u) ** .55 - 1) * min(1, (1.475 - z) / .05 if z > 1.42 else 1)
        out.append((z, r[1] + g, r[2] + g, r[3]))
        z += step / 7
    return out


def field(m):
    V, S, Yk = "Vest canvas", "Mist cloth", "Yoke cloth"
    vs = m.stack(quilted(VEST), V, SKIRT, sides=52, per=1)
    for f in {f for v in vs for f in v.link_faces}:
        if f.calc_center_median().z > 1.394 and len(f.verts) == 4:
            f.material_index = SLOT[Yk]
    ring(m, VEST, .858, .873, .0015, "Deep blue", SKIRT, 52, -.012)
    strip(m, VEST, [(0, .868 + (1.478 - .868) * i / 30) for i in range(31)], .0075, "Deep blue", SKIRT, .0022, .012)
    for z in (.95, 1.18, 1.33):
        m.puck(surf(VEST, z, math.radians(-90), .0035), Y, .0085, .006, "Champagne", SKIRT, .0015, sides=16)
    collar(m, Yk, .080, 1.470, 1.508, .014, .003)
    emblem(m, VEST, -40, 1.350)
    ranks(m, VEST, 1.350, 34, 3.6)
    for sx in (-1, 1):                                                           # deep pockets
        for part, z0, z1, g in (("Vest canvas", .884, .950, .012), ("Deep blue", .940, .970, .0145)):
            w = 20
            rows = [[surf(VEST, z, math.radians(-90 + sx * 42 + lerp(-w, w, k / 10)), h) for k in range(11)] + [surf(VEST, z, math.radians(-90 + sx * 42 + lerp(w, -w, k / 10)), -.009) for k in range(11)]
                    for z, h in ((z0, g - .005), (z0 + .008, g), (z1 - .006, g), (z1, g - .004))]
            m.loops(rows, part, SKIRT)
    for t, sx, d, o in arms(m, .415, S, "Deep blue", .36):
        m.tube(o, d, [(-.040, .046, .040), (-.030, .058, .051), (.010, .067, .060), (.040, .066, .059), (.052, .062, .055), (.050, .050, .044)], V, [f"shoulder_{t}", f"upper_arm_{t}"], sides=26, per=2)
        W = [f"thigh_{t}", f"shin_{t}"]
        m.stack([(.27, .058, .064, .008), (.33, .074, .080, .006), (.40, .072, .078, .003), (.51, .070, .077, -.002), (.65, .078, .087, 0), (.80, .082, .096, .002), (.95, .061, .088, .002)], "Slate cloth", W, x=sx * .104, sides=26, per=3)
        knee = [(.44, .073, .080, .000), (.45, .0765, .0835, 0), (.51, .0765, .0835, -.002), (.57, .0785, .0865, -.001), (.58, .074, .082, -.001)]
        m.loops([[Vector((sx * .104 + rx * math.sin(math.radians(a)), yc - ry * math.cos(math.radians(a)), z)) for a in range(-62, 63, 12)] for z, rx, ry, yc in catmull(knee, 2)], "Deep blue", W, cap=False, closed=False)
        F = [f"foot_{t}"]
        m.stack([(.016, .052, .134, -.045), (.040, .053, .133, -.043), (.066, .051, .117, -.032), (.090, .050, .090, -.012), (.115, .049, .066, .005), (.135, .048, .059, .010)], "Tan leather", F, x=sx * .108, sides=28, per=3)
        m.stack([(0, .052, .134, -.045), (.004, .057, .139, -.045), (.022, .057, .139, -.045), (.026, .052, .134, -.045)], "Deep blue", F, x=sx * .108, sides=28, per=1)
        m.stack([(.105, .050, .060, .010), (.14, .053, .062, .010), (.22, .062, .070, .009), (.295, .068, .075, .008), (.305, .066, .073, .008)], "Tan leather", [f"shin_{t}"], x=sx * .106, sides=26, per=2)
        m.stack([(.272, .068, .075, .008), (.274, .0745, .0820, .008), (.308, .0765, .0840, .007), (.310, .070, .077, .007)], "Sand cloth", [f"shin_{t}"], x=sx * .106, sides=26, per=1, cap=False)
    pelvis(m, "Slate cloth", .002)


# ------------------------------------------------------------------ gear, each piece on one bone
def backpack(m):
    C, S, K = "Gear canvas", "Sand cloth", "Champagne"
    b, y = ["chest"], .172
    row = lambda z, rx, ry, q=0: (z, rx, ry, y + ry * .55 + q)
    m.stack([(1.045, .085, .045, y + .030), (1.055, .118, .062, y + .032), (1.12, .138, .072, y + .034), (1.24, .140, .072, y + .034), (1.35, .126, .062, y + .030), (1.385, .095, .045, y + .026), (1.392, .060, .025, y + .026)], C, b, sides=36, per=3, n=2.8)
    m.stack([(1.268, .1405, .0725, y + .034), (1.270, .1465, .0785, y + .034), (1.345, .1335, .0690, y + .030), (1.392, .100, .050, y + .026), (1.400, .060, .028, y + .026)], S, b, sides=36, per=2, n=2.8)
    m.stack([(1.075, .080, .020, y + .098), (1.085, .092, .028, y + .098), (1.17, .092, .028, y + .098), (1.182, .080, .018, y + .098)], C, b, sides=28, per=2, n=3)
    m.rbox((0, y + .119, 1.262), (.026, .012, .052), "Tan leather", b, .004)
    m.puck((0, y + .127, 1.246), Y, .0075, .006, K, b, .0015, sides=14)
    m.tube((-.150, y + .040, 1.432), X, [(0, .020, .020), (.006, .040, .040), (.02, .043, .043), (.28, .043, .043), (.294, .040, .040), (.300, .020, .020)], "Mist cloth", b, sides=24, per=1)
    for x in (-.085, .085):
        m.ring((x, y + .040, 1.432), X, .044, .0042, "Tan leather", b, sides=24, rnd=6, tall=2.2)
        strip(m, VEST, over(VEST, x, 1.20, 1.16), .0145, S, b, .0075, .004)
        m.rbox(surf(VEST, 1.225, math.radians(-90) + math.asin(x / at_z(VEST, 1.225)[1]), .008), (.036, .010, .014), K, b, .003)
    m.rbox((0, y - .010, 1.23), (.180, .070, .250), C, b, .020)                    # padded back


def pouches(m):
    b = ["spine"]
    BELT = [(z, rx + .001, ry + .001, yc) for z, rx, ry, yc in VEST]
    ring(m, BELT, 1.062, 1.098, .0050, "Tan leather", b, 44, -.006)
    m.rbox(surf(BELT, 1.080, math.radians(-90), .006), (.044, .010, .042), "Champagne", b, .004)
    for a, w, tall in ((-58, .070, .085), (58, .070, .085), (104, .055, .100), (-104, .055, .070)):
        q = math.radians(a - 90)
        p, n = surf(BELT, 1.066, q, .021), (surf(BELT, 1.066, q, .1) - surf(BELT, 1.066, q)).normalized()
        turn = Matrix((Z.cross(n), n, Z)).transposed().to_4x4()
        turn = Matrix((n.cross(Z), n, Z)).transposed().to_4x4()
        m.rbox(p - Z * (tall / 2 - .030), (w, .036, tall), "Gear canvas", b, .009, turn)
        m.rbox(p + n * .002 + Z * .017, (w + .006, .040, .034), "Sand cloth", b, .009, turn)


def lamp(m):
    """Sits on the left shoulder strap line, so it clears the jaw and any haircut."""
    b, x = ["chest"], .118
    r = at_z(VEST, 1.432)
    base = Vector((x, -.052, 1.440))
    m.rbox(base, (.040, .062, .012), "Tan leather", b, .005)
    m.puck(base + Vector((0, 0, .012)), Z, .011, .018, "Champagne", b, .002, sides=16)
    c = base + Vector((0, .006, .030))
    m.tube(c + Y * .030, -Y, [(0, .010, .010), (.006, .0175, .0175), (.044, .0205, .0205), (.060, .0230, .0230), (.061, .0185, .0185)], "Deep blue", b, sides=22, per=1)
    m.puck(c - Y * .0315, Y, .0190, .004, "Clear light", b, .001, sides=22)


def hat(m):
    H, B, c = "Hat straw", "Sash", -.004
    b = ["head"]
    out = [(1.722, .158, .172), (1.728, .150, .164), (1.742, .118, .132), (1.750, .1065, .1205), (1.785, .1035, .1165), (1.812, .094, .106), (1.830, .070, .080), (1.836, .030, .034), (1.8368, .0004, .0004)]
    ins = [(1.8328, .0004, .0004), (1.832, .028, .032), (1.826, .066, .076), (1.808, .0905, .1025), (1.785, .100, .113), (1.750, .103, .117), (1.738, .116, .130), (1.724, .149, .163), (1.719, .157, .171)]
    n = m.fit(44)
    wave = lambda a, rx: 0 if rx < .12 else .006 * math.cos(2 * a) * (rx - .12) / .038
    m.loops([[Vector((rx * math.cos(ANG(k, n)), c + ry * math.sin(ANG(k, n)), z + .006 + wave(ANG(k, n), rx))) for k in range(n)] for z, rx, ry in out + ins + out[:1]], H, b, cap=False)
    m.loops([[Vector(((rx + g) * math.cos(ANG(k, n)), c + (ry + g) * math.sin(ANG(k, n)), z + .006)) for k in range(n)] for z, rx, ry, g in ((1.748, .1067, .1207, 0), (1.749, .1067, .1207, .003), (1.773, .1046, .1180, .003), (1.774, .1045, .1178, 0))], B, b, cap=False)


def satchel(m):
    """Strap from the left shoulder to a bag at the right hip."""
    b = ["chest"]
    rows = [(z, rx + .0025, ry + .0025, yc) for z, rx, ry, yc in CARDIGAN]
    front = [(-126, 1.030), (-92, 1.045), (-62, 1.085), (-38, 1.16), (-12, 1.26), (12, 1.35), (27, 1.41), (50, 1.437), (90, 1.446)]
    back = [(130, 1.437), (158, 1.40), (178, 1.31), (198, 1.19), (214, 1.075), (222, 1.030)]
    strip(m, rows, [tuple(p) for p in catmull([list(p) for p in front + back], 5)], .0125, "Tan leather", b, .0050, .001)
    q = math.radians(-140 - 90)                                                  # behind the hip, where the arm swings past it
    p, n = surf(rows, .960, q, .036), (surf(rows, .960, q, .1) - surf(rows, .960, q)).normalized()
    turn = Matrix((n.cross(Z), n, Z)).transposed().to_4x4()
    side = turn.to_3x3() @ X
    m.rbox(p, (.190, .058, .150), "Gear canvas", b, .020, turn)
    m.rbox(p + n * .005 + Z * .034, (.197, .060, .092), "Tan leather", b, .020, turn)
    m.puck(p + n * .036 + Z * .004, n, .009, .006, "Champagne", b, .0015, sides=14)
    for sx in (-1, 1):
        m.rbox(p + side * sx * .078 - n * .012 + Z * .080, (.026, .020, .034), "Tan leather", b, .005, turn)


OUTFITS = dict(uniform=uniform, cardigan=lambda m: bl.civilian(m, 36, 2, 8, .62), tunic=tunic, dungarees=dungarees, field=field)
GEAR = dict(backpack=backpack, pouches=pouches, lamp=lamp, hat=hat, satchel=satchel)


def cloths():
    reset()
    material("Skin", (.47, .25, .14), 0, .6)
    film()
    for n, c in CLOTH.items():
        material(n, c, 0, .6 if n == "Tan leather" else .82)
    material("Champagne", (.66, .55, .40), .92, .3), material("Clear light", MINT, 0, .4, 1.3)


tris = lambda obs: sum(len(p.vertices) - 2 for o in obs for p in o.data.polygons)
for name in ARGS or [*OUTFITS, "gear"]:
    for part in (GEAR if name == "gear" else [name]):
        cloths()
        m = Model(DETAIL.get(part, .66))
        (GEAR.get(part) or OUTFITS[part])(m)
        arm, pieces = m.rig("Kit_" + part, bones(1), coat_rule)
        for p in pieces:
            light_uv(p, 1)
        bpy.ops.object.select_all(action="DESELECT")
        select(arm, *pieces)
        bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "raw", f"kit_{part}.glb"), export_format="GLB", use_selection=True, export_animations=False)
        print("BUILD OK", part, tris(pieces), "triangles", [p.name for p in pieces], flush=True)
