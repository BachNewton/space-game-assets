"""Builds the Tenders' humanoid body, with and without its thruster and tether pack.

    python ..\\tools\\run_blender.py build_tender.py
Writes raw/tender_crew.glb, raw/tender_eva.glb (still without clips; clips.py adds them) and tender_pack.glb.
Everything is a rigid part on one bone, so nothing smears: it is a machine and moves like one.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

GREEN = MINT
ARM_DIR = Vector((.643, 0, -.766))
SHOULDER = Vector((.205, .004, 1.222))
A1, A2, PALM, F1, F2 = .235, .225, .085, .042, .040
S = .97

BONES = {"hips": ((0, 0, .84), (0, 0, .95), None), "spine": ((0, 0, .95), (0, 0, 1.05), "hips"), "chest": ((0, 0, 1.05), (0, 0, 1.28), "spine"),
         "neck": ((0, 0, 1.28), (0, 0, 1.37), "chest"), "head": ((0, 0, 1.37), (0, 0, 1.62), "neck"),
         "brow": ((0, 0, 1.505), (0, 0, 1.56), "head")}
for t, sx in (("L", 1), ("R", -1)):
    d = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z))
    o = Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
    a = [o, o + d * A1, o + d * (A1 + A2), o + d * (A1 + A2 + PALM), o + d * (A1 + A2 + PALM + F1), o + d * (A1 + A2 + PALM + F1 + F2)]
    BONES[f"shoulder_{t}"] = ((sx * .05, .004, 1.235), a[0], "chest")
    BONES[f"upper_arm_{t}"] = (a[0], a[1], f"shoulder_{t}")
    BONES[f"forearm_{t}"] = (a[1], a[2], f"upper_arm_{t}")
    BONES[f"hand_{t}"] = (a[2], a[3], f"forearm_{t}")
    BONES[f"fingers_{t}"] = (a[3], a[4], f"hand_{t}")
    BONES[f"fingertips_{t}"] = (a[4], a[5], f"fingers_{t}")
    BONES[f"thigh_{t}"] = ((sx * .092, 0, .80), (sx * .097, -.004, .445), "hips")
    BONES[f"shin_{t}"] = ((sx * .097, -.004, .445), (sx * .100, .010, .098), f"thigh_{t}")
    BONES[f"foot_{t}"] = ((sx * .100, .010, .098), (sx * .104, -.13, .03), f"shin_{t}")
    BONES[f"eye_{t}"] = ((sx * .060, -.12, 1.498), (sx * .060, -.12, 1.528), "head")
VOICE = [(-.044, .0035), (-.022, .001), (0, 0), (.022, .001), (.044, .0035)]     # five small lights in a gentle smile: across, up
for i, (u, w) in enumerate(VOICE):
    BONES[f"voice_{i + 1}"] = ((u, -.118, 1.445 + w), (u, -.118, 1.470 + w), "head")

TORSO = [(1.015, .100, .085, 0), (1.025, .140, .112, 0), (1.07, .172, .134, 0), (1.14, .190, .143, 0), (1.20, .186, .136, 0), (1.245, .152, .112, 0),
         (1.272, .100, .082, 0), (1.280, .060, .058, 0)]
PELVIS = [(.772, .060, .062, 0), (.785, .104, .088, 0), (.83, .138, .108, 0), (.885, .142, .110, 0), (.918, .118, .094, 0), (.926, .080, .070, 0)]
HEAD = [(1.378, .060, .050, 0), (1.388, .098, .080, 0), (1.42, .128, .104, 0), (1.47, .138, .113, 0), (1.53, .137, .112, 0), (1.575, .116, .094, 0),
        (1.594, .078, .062, 0), (1.598, .040, .034, 0)]
HN, TN = 2.7, 2.4                                # how square the head and torso sections are


def skin_of(rows, n, zc, turn=-90.0, flat=False):
    """on(u, w, grow) for a stacked shape: u metres around it, w metres up from zc."""
    def on(u, w, g):
        _, rx, ry, yc = at_z(rows, zc + w)
        a = math.radians(turn) + u / ((rx + ry) / 2)
        c, s = se(math.cos(a), n), se(math.sin(a), n)
        if flat:                                 # u is then true sideways distance, so small marks keep their shape
            c = min(max(u / rx, -.97), .97)
            s = -(1 - abs(c) ** n) ** (1 / n)
        nx, ny = c / rx, s / ry
        k = math.hypot(nx, ny)
        return Vector((rx * c + g * nx / k, yc + ry * s + g * ny / k, zc + w))
    return on


def palette(eva):
    reset()
    material("Tender enamel", (.62, .58, .50), .15, .45)
    material("Graphite", (.040, .043, .048), .35, .5)
    material("Steel", (.42, .43, .44), .95, .32)
    material("Face glass", (.010, .016, .016), 0, .16)
    material("Tender light", GREEN, 0, .4, 1.1)
    material("Turquoise part", (.055, .34, .33), .2, .45)
    material("Marigold part", (.72, .32, .040), .2, .45)
    material("Blue part", (.030, .085, .24), .2, .45)
    if eva:
        material("Coral part", (.62, .13, .085), .2, .45)


def body(m):
    E, G, ST, L = "Tender enamel", "Graphite", "Steel", "Tender light"
    # trunk
    m.stack(TORSO, E, ["chest"], sides=44, per=3, n=TN)
    m.stack(PELVIS, E, ["hips"], sides=40, per=3, n=TN)
    m.stack([(.90, .092, .078, 0), (1.04, .092, .078, 0)], G, ["spine"], per=1, sides=28)
    for z in (.940, .966, .992):
        m.ring((0, 0, z), Z, .094, .0125, G, ["spine"], squash=.85, sides=32, rnd=8, tall=.95)
    front = skin_of(TORSO, TN, 1.17)
    m.decal(front, (0, .0), (.026, .026), ST, ["chest"], grow=.004, sides=32, rings=2)      # service lamp
    m.decal(front, (0, .0), (.0185, .0185), L, ["chest"], grow=.0055, dome=.003, sides=28, rings=3)
    for i, c in enumerate(("Turquoise part", "Marigold part", "Blue part")):                  # one plate for each ship it calls home
        m.decal(front, (.088 + i * .019, .028), (.0072, .015), c, ["chest"], grow=.0045, n=5, sides=20, rings=1)
    back = skin_of(TORSO, TN, 1.15, 90)
    m.decal(back, (0, 0), (.072, .072), G, ["chest"], grow=.003, n=4, sides=36, rings=2)     # pack latch and charging socket
    c = back(0, 0, .004)
    m.ring(c, Y, .040, .006, ST, ["chest"], sides=28)
    m.puck(c, Y, .020, .010, L, ["chest"], .002, sides=20)
    for u, w in ((-.052, .052), (.052, .052), (-.052, -.052), (.052, -.052)):
        m.puck(back(u, w, .003), Y, .0075, .008, ST, ["chest"], .0015, sides=12)
    # neck and head
    m.stack([(1.265, .046, .046, 0), (1.40, .046, .046, 0)], G, ["neck"], per=1, sides=24)
    for z in (1.300, 1.326, 1.352):
        m.ring((0, 0, z), Z, .046, .0115, G, ["neck"], sides=28, tall=1.0)
    m.stack(HEAD, E, ["head"], sides=52, per=4, n=HN)
    face = skin_of(HEAD, HN, 1.476, flat=True)
    m.decal(face, (0, 0), (.107, .0590), G, ["head"], grow=.0040, n=3.2, sides=48, rings=3)
    m.decal(face, (0, 0), (.100, .0525), "Face glass", ["head"], grow=.0065, dome=.0015, n=3.2, sides=48, rings=4)
    for t, sx in (("L", 1), ("R", -1)):
        m.decal(face, (sx * .060, .020), (.0155, .0205), L, [f"eye_{t}"], grow=.0088, dome=.0015, sides=48, rings=3, sink=-.0070)
        m.puck((sx * .1385, 0, 1.505), X, .034, .022, G, ["head"], .005)                    # brow hinges
        m.puck((sx * .1500, 0, 1.505), X, .020, .012, ST, ["head"], .003, sides=20)
    for i, (u, w) in enumerate(VOICE):           # speech: each light stretches tall with the voice
        m.decal(face, (u, w - .030), (.0050, .0040), L, [f"voice_{i + 1}"], grow=.0088, dome=.0008, sides=16, rings=2, sink=-.0070)
    loops = []                                   # the brow: a lid over the face that lifts and tilts
    for i in range(25):
        a = lerp(-.185, .185, i / 24)
        taper = 1 - .55 * abs(i / 12 - 1) ** 3
        low, high = 1.541, 1.541 + .030 * taper
        on = skin_of(HEAD, HN, 0)
        u = a * .90
        loops.append([on(u, low, .0045), on(u, low - .001, .012), on(u, low + .004, .0165), on(u, (low + high) / 2, .0165),
                      on(u, high - .003, .014), on(u, high, .009), on(u, high - .002, .004)])
    m.loops(loops, E, ["brow"])
    for sx in (-1, 1):                           # handle feet
        m.puck((sx * .070, 0, 1.589), Z, .020, .022, G, ["head"], .004, sides=20)
    m.hose([(-.070, 0, 1.585), (-.070, 0, 1.612), (-.052, 0, 1.643), (0, 0, 1.654), (.052, 0, 1.643), (.070, 0, 1.612), (.070, 0, 1.585)], .0125, G, ["head"], per=5, sides=14)
    m.hose([(-.036, 0, 1.6505), (0, 0, 1.654), (.036, 0, 1.6505)], .0165, "Marigold part", ["head"], per=5, sides=14)

    for t, sx in (("L", 1), ("R", -1)):
        d = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z))
        o = Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        hinge = d.cross(Y).normalized()
        ua, fa, ha = [f"upper_arm_{t}"], [f"forearm_{t}"], [f"hand_{t}"]
        m.tube(o - X * sx * .075, X * sx, [(0, .040, .040), (.075, .036, .036)], G, [f"shoulder_{t}"], per=1)
        m.blob(o, (.050, .050, .050), G, ua)
        cap = "Marigold part" if t == "R" else E
        m.tube(o, d, [(-.056, .012, .012), (-.050, .034, .032), (-.030, .058, .054), (.000, .067, .061), (.035, .065, .059), (.052, .060, .055), (.054, .050, .046)], cap, ua, sides=28)
        m.tube(o, d, [(.04, .027, .027), (A1, .027, .027)], G, ua, per=1, sides=18)
        m.tube(o, d, [(.074, .034, .032), (.080, .043, .040), (.12, .046, .043), (.180, .043, .040), (.187, .034, .032)], E, ua, sides=24)
        m.puck(o + d * A1, hinge, .035, .062, G, fa, .006)
        m.puck(o + d * A1, hinge, .020, .070, ST, fa, .003, sides=20)
        m.tube(o + d * A1, d, [(.0, .026, .026), (A2 - .01, .024, .024)], G, fa, per=1, sides=18)
        m.tube(o + d * A1, d, [(.040, .036, .034), (.046, .048, .045), (.085, .056, .052), (.135, .054, .050), (.186, .046, .042), (.193, .036, .033)],
               "Turquoise part" if t == "L" else E, fa, sides=28)
        w = o + d * (A1 + A2)
        m.blob(w, (.026, .026, .026), G, ha, u=16, v=10)
        m.tube(w, d, [(.010, .022, .016), (.016, .032, .021), (.040, .044, .0225), (.068, .046, .0215), (.084, .040, .018), (.088, .030, .012)], E, ha, sides=24)
        for i in range(3):                       # three fingers in two segments, and a thumb
            y = -.0285 + i * .0285
            fan = (d + Vector((0, (i - 1) * .05, 0))).normalized()
            b = w + d * PALM + Vector((0, y, 0))
            m.blob(b, (.0125, .0125, .0125), G, ha, u=12, v=8)
            m.tube(b, fan, [(0, .0108, .0108), (.006, .0125, .0122), (F1 - .003, .0122, .0118)], G, [f"fingers_{t}"], sides=12, per=2)
            k = b + fan * F1
            m.blob(k, (.0122, .0122, .0120), G, [f"fingers_{t}"], u=12, v=8)
            long = F2 + (.004 if i == 1 else 0)
            m.tube(k, fan, [(0, .0112, .0110), (long * .6, .0118, .0112), (long * .9, .0100, .0092), (long, .0050, .0045)], G, [f"fingertips_{t}"], sides=12, per=2)
        b = w + d * .032 + Vector((0, -.032, 0))
        td = (d + Vector((0, -.95, 0))).normalized()
        m.blob(b, (.0165, .0165, .0165), G, ha, u=12, v=8)
        m.tube(b, td, [(0, .0135, .0135), (.030, .0130, .0128), (.052, .0118, .0110), (.064, .0060, .0055)], G, ha, sides=12, per=2)
        # legs
        th, sh, ft = [f"thigh_{t}"], [f"shin_{t}"], [f"foot_{t}"]
        x = sx * .092
        m.blob((x, 0, .80), (.052, .052, .052), G, ["hips"])
        m.stack([(.47, .034, .034, -.003), (.80, .034, .034, 0)], G, th, x=sx * .0945, per=1, sides=18)
        m.stack([(.512, .046, .050, -.002), (.520, .056, .062, -.002), (.60, .064, .071, 0), (.70, .068, .075, .002), (.745, .062, .068, .002), (.757, .048, .054, .002)], E, th,
                x=sx * .0955, sides=28)
        k = Vector((sx * .097, -.004, .445))
        m.puck(k, X, .046, .078, G, sh, .008)
        m.puck(k, X, .026, .088, ST, sh, .003, sides=20)
        m.stack([(.115, .032, .032, .008), (.44, .032, .032, -.003)], G, sh, x=sx * .0985, per=1, sides=18)
        m.stack([(.140, .046, .050, .008), (.148, .058, .062, .008), (.20, .064, .070, .007), (.30, .064, .071, .003), (.36, .057, .062, .001), (.385, .050, .054, 0), (.391, .040, .044, 0)],
                "Blue part" if t == "R" else E, sh, x=sx * .0985, sides=28)
        m.blob((sx * .100, .010, .102), (.036, .036, .036), G, ft, u=16, v=10)
        m.stack([(.018, .056, .118, -.040), (.030, .059, .121, -.040), (.050, .057, .114, -.036), (.072, .050, .088, -.018), (.090, .040, .056, .002), (.096, .028, .040, .006)], E, ft,
                x=sx * .102, sides=36, n=2.5)
        m.stack([(0, .052, .114, -.040), (.004, .057, .119, -.040), (.018, .059, .121, -.040), (.021, .054, .116, -.040)], G, ft, x=sx * .102, sides=36, per=1, n=2.5)


nozzles = []


def pack(m, at=Vector((0, 0, 0)), bone=("chest",)):
    """Thruster and tether pack. `at` is where the wearer's latch sits; the pack is built around it."""
    E, G, ST, L, C = "Tender enamel", "Graphite", "Steel", "Tender light", "Coral part"
    c = list(bone)
    v = lambda x, y, z: at + Vector((x, y, z))
    m.puck(v(0, .010, 0), Y, .060, .030, G, c, .005)
    m.stack([(-.150 + at.z, .080, .040, .068 + at.y), (-.140 + at.z, .112, .054, .068 + at.y), (-.05 + at.z, .128, .062, .068 + at.y), (.06 + at.z, .126, .060, .068 + at.y),
             (.125 + at.z, .104, .050, .066 + at.y), (.138 + at.z, .070, .034, .066 + at.y)], E, c, x=at.x, sides=40, n=3.2)
    m.rbox(v(0, .132, .055), (.120, .012, .060), G, c, .005)
    m.rbox(v(0, .138, .055), (.092, .008, .014), L, c, .003)
    # tether reel under the pack, with its cable led out to a hook at the hip
    r = v(0, .075, -.185)
    m.puck(r, X, .034, .150, ST, c, .003)
    for sx in (-1, 1):
        m.puck(r + X * sx * .070, X, .054, .016, C, c, .004)
        m.puck(r + X * sx * .082, X, .018, .014, G, c, .003, sides=16)
        m.rbox(r + Vector((sx * .092, 0, .045)), (.012, .034, .110), G, c, .004)
    for i in range(9):
        m.ring(r + X * (-.052 + i * .013), X, .036, .0062, G, c, sides=20, rnd=6, tall=1.0)
    end = v(.215, .020, -.225)
    m.hose([r + Vector((.045, .040, .010)), r + Vector((.090, .050, -.030)), r + Vector((.160, .020, -.045)), end], .0058, G, c, per=5, sides=8)
    m.ring(end + Vector((.020, -.006, 0)), Z, .019, .0050, ST, c, sides=20)
    for sx in (-1, 1):
        for z, y, dirs in ((.200, .060, ((sx, 0, 0), (0, 0, 1), (0, -1, 0), (0, 1, 0))), (-.115, .110, ((sx, 0, 0), (0, 0, -1), (0, 1, 0)))):
            p = v(sx * .295, y, z)
            m.rbox(p, (.050, .056, .050), C, c, .010)
            s = v(sx * .100, .070, .080 if z > 0 else -.090)
            m.hose([s, s.lerp(p, .5) + Vector((0, .012, 0)), p], .0125, G, c, per=4, sides=10)
            for q in dirs:
                q = Vector(q)
                far = .028 if abs(q.y) > .5 else .025
                m.tube(p + q * (far - .004), q, [(0, .009, .009), (.022, .0155, .0155)], ST, c, sides=12, per=1)
                nozzles.append((p + q * (far + .020), q))


def nodes(arm):
    out = [node("Pack", LATCH, arm, "chest", (0, -1, 0))]
    for t, sx in (("L", 1), ("R", -1)):
        d = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z))
        g = Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z)) + d * (A1 + A2 + PALM * .92) + Vector((-sx * .766, 0, -.643)) * .032
        e = node(f"Hand_{t}", g, arm, f"hand_{t}")           # a tool's own axes fit straight on: -Y along the fingers, +Z toward the thumb
        e.matrix_world = Matrix.Translation(g) @ Matrix(((-d).cross(-Y), -d, -Y)).transposed().to_4x4()
        out.append(e)
    out.append(node("Handle", (0, 0, 1.654), arm, "head"))
    return out


LATCH = skin_of(TORSO, TN, 1.15, 90)(0, 0, .010)
if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "raw"), exist_ok=True)
    for eva in (False, True):
        palette(eva)
        m = Model(.60 if eva else .74)
        body(m)
        if eva:
            nozzles.clear()
            pack(m, LATCH)
            for sx in (-1, 1):                       # magnets in the soles
                for y in (-.125, .045):
                    m.rbox((sx * .102, y, .012), (.098, .030, .016), "Tender light", [f"foot_{'L' if sx > 0 else 'R'}"], .004)
        arm, pieces = m.rig("TenderEva" if eva else "Tender", BONES)
        extra = nodes(arm)
        if eva:
            extra += [node(f"RCS_{i + 1:02d}", p, arm, "chest", q) for i, (p, q) in enumerate(nozzles)]
            extra += [node("Tether", LATCH + Vector((.238, .014, -.225)), arm, "chest", (1, 0, 0))]
            extra += [node(f"Lamp_{t}", (sx * .060, -.13, 1.496), arm, "head") for t, sx in (("L", 1), ("R", -1))]
        extra.append(capsule("Collision_Suit" if eva else "Collision_Body", .30, 0, 1.70, arm))
        export(os.path.join(HERE, "raw", "tender_eva.glb" if eva else "tender_crew.glb"), [arm, *pieces, *extra])
    if True:                                     # the pack alone: origin at the latch, wearer's front toward -Y
        palette(True)
        nozzles.clear()
        m = Model()
        pack(m)
        root = bpy.data.objects.new("TenderPack", None)
        bpy.context.collection.objects.link(root)
        ob = m.mesh("Pack_Body")
        ob.parent = root
        select(ob)
        bpy.ops.object.material_slot_remove_unused()
        ex = [node(f"RCS_{i + 1:02d}", p, None, None, q, root) for i, (p, q) in enumerate(nozzles)] + [node("Tether", (.238, .014, -.225), None, None, (1, 0, 0), root)]
        ex.append(cbox("Collision_Pack", (.60, .16, .46), (0, .075, .0), root))
        export(os.path.join(HERE, "tender_pack.glb"), [root, ob, *ex])
