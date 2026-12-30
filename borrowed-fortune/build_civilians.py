"""Builds three Pellin who don't serve on a ship: a wharf net-mender, a terrace gardener and a retired crane hand.

Run:  python run_blender.py build_civilians.py      (SHOTS=60 or 61 renders one picture, DRAFT=1 draws it small)

Writes civilians/pellin_resident.glb, pellin_townsperson.glb, pellin_elder.glb with the shared movement clips, and
renders/60 and 61. They share the crew's skeleton; build, hair, skin and clothes are their own.
"""
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
from build_character import *                    # noqa: E402,F403
from movement import build as move               # noqa: E402

OUT = os.path.join(HERE, "civilians")
SK, TOP, UNDER, LEGS, SHOE, TRIM = range(6)
FRONT = math.radians(-90)


def mats(tag, tone, top, under, legs, shoe, trim):
    names = ("skin", "top", "shirt", "trousers", "shoes", "trim")
    cols = (skin_of(tone), top, under, legs, shoe, trim)
    return [material(f"{tag} {n}", c, 0, .6 if n == "skin" else .82) for n, c in zip(names, cols)]


def wide(rows, w, d, belly=0.0):
    """Body sections made broader or deeper; belly pushes the front out round the waist."""
    out = []
    for z, a, b, c in rows:
        k = belly * math.exp(-((z - .87) / .09) ** 2)
        out.append((z, a * w + k * .5, b * d + k, c - k * .8))
    return out


def body(s, rows, slim=1.0, sleeve="long", boots=.24, legs=1.0):
    """Torso, sleeves, trousers, shoes and hands."""
    s.stack(rows, TOP, ["hips", "spine", "chest", "thigh_L", "thigh_R"], sides=44, per=4)
    s.loops([[V((r * math.cos(a), .004 + r * 1.05 * math.sin(a), z)) for a in turn(24)] for z, r in ((1.095, .066), (1.146, .0565), (1.148, .0515), (1.12, .0505))],
            UNDER, ["chest", "neck"], cap=False)
    for t, sx in (("L", 1), ("R", -1)):
        d, o = V((sx * ARM.x, 0, ARM.z)), V((sx * SHOULDER.x, 0, SHOULDER.z))
        limb = [f"upper_arm_{t}", f"forearm_{t}"]
        end = {"long": UPPER + FORE - .03, "elbow": .285, "short": .17}[sleeve]
        arm = [(-.060, .016, .014), (-.036, .034, .030), (0, .045, .042), (.05, .047, .044), (.13, .043, .040)]
        arm += {"long": [(.22, .040, .038), (.32, .040, .037), (.42, .036, .033), (end, .035, .032)], "elbow": [(.22, .040, .038), (end, .042, .040)], "short": [(end, .046, .044)]}[sleeve]
        s.tube(o, d, [(p, a * slim, b * slim) for p, a, b in arm], TOP, [f"shoulder_{t}", *limb], sides=22, per=3)
        a, b = arm[-1][1] * slim, arm[-1][2] * slim
        s.tube(o, d, [(end - .022, a, b), (end - .020, a + .006, b + .006), (end + .004, a + .006, b + .006), (end + .006, a - .004, b - .004)], TRIM, limb, sides=22, per=1)
        s.tube(o, d, [(min(end - .02, .24), .030, .028), (.30, .031, .029), (.36, .029, .027), (.44, .024, .021), (UPPER + FORE + .008, .022, .019)], SK, limb, sides=18)
        hand(s, t, sx, SK)
        leg = [f"thigh_{t}", f"shin_{t}"]
        s.stack([(z, a * legs, b * legs, c) for z, a, b, c in (*(((boots - .012, .0475, .055, .008), (boots + .03, .046, .053, .008)) if boots < .15 else ((boots - .03, .042, .046, .008),)), (.30, .047, .051, .004), (.385, .050, .054, -.004), (.50, .057, .063, -.002),
                                                             (.60, .063, .074, .002), (.67, .060, .080, .004), (.73, .046, .064, .004))], LEGS, leg, x=sx * .080, sides=24)
        shaft = [(.105, .042, .054, .008)] + ([(.17, .047, .052, .010), (boots, .052, .056, .008)] if boots > .15 else [(boots, .043, .050, .008)])
        s.stack([(0, .043, .105, -.036), (.012, .046, .110, -.036), (.028, .046, .108, -.035), (.050, .044, .094, -.026), (.075, .041, .066, -.006), *shaft],
                SHOE, [f"shin_{t}", f"foot_{t}"], x=sx * .084, sides=24, per=3)


TRUNK = ["hips", "spine", "chest", "thigh_L", "thigh_R"]


def layer(s, rows, z0, z1, grow, mat):
    """A garment lying on the trunk: its points and weights follow the body's own, so nothing shows through when it moves."""
    pts = [r for r in smooth(rows, 4) if z0 <= r[0] <= z1]
    ring = lambda r, g, dz=0.0: [V(((r[1] + g) * math.cos(t), r[3] + (r[2] + g) * math.sin(t), r[0] + dz)) for t in turn(44)]
    s.loops([ring(pts[0], -.002 if z0 > .7 else grow * .4, 0 if z0 > .7 else -grow), *[ring(r, grow) for r in pts], ring(pts[-1], -.002)], mat, TRUNK, cap=z0 < .7)


def panel(s, rows, z0, z1, half, mat, bones, grow=.006, n=10, across=9):
    """Cloth lying on the front of the body, half radians to each side of the middle."""
    a = np.linspace(-half, half, across)
    s.loops([[on(rows, z, FRONT + q, grow) for q in a] + [on(rows, z, FRONT + q, grow - .008) for q in a[::-1]] for z in np.linspace(z0, z1, n)], mat, bones)


def skirt(s, top, z1, mat, flare, sides=44):
    """Hanging cloth from the waist to z1, open at the bottom, moved by the thighs."""
    z0, a, b, c = top
    outer = [(z0 + (z1 - z0) * u, a + flare * u, b + flare * 1.05 * u, c) for u in np.linspace(0, 1, 8)]
    rows = outer + [(z1, a + flare - .008, b + flare - .008, c), (z0 - .02, a - .010, b - .010, c)]
    s.loops([[V((p * math.cos(t), q + r * math.sin(t), z)) for t in turn(sides)] for z, p, r, q in rows], mat, ["hips", "thigh_L", "thigh_R"], cap=False)


def resident(name="PellinResident"):
    """Mends cargo nets and runs the wharf's supper table: stout, curly, apron and rolled sleeves."""
    s, arm = Skin(mats("Resident", "peach", (.55, .17, .13), (.55, .50, .42), (.10, .14, .17), (.13, .075, .045), (.60, .37, .09))), rig(name)
    rows = wide(TORSO, 1.10, 1.10, .022)
    body(s, rows, 1.08, "elbow", .13, 1.08)
    layer(s, rows, .64, .845, .005, LEGS)
    panel(s, rows, .84, 1.055, .62, UNDER, ["spine", "chest"])                                      # apron: bib, skirt, straps, pocket
    band = [(z, a, b, c) for z, a, b, c in smooth(rows, 12) if .825 <= z <= .865]
    s.loops([[V(((a + g) * math.cos(t), c + (b + g) * math.sin(t), z)) for t in turn(44)] for (z, a, b, c), g in ((band[0], -.002), (band[0], .009), (band[-1], .009), (band[-1], -.002))],
            TRIM, ["hips", "spine"], cap=False)
    t = np.linspace(-1.05, 1.05, 15)
    hem = [(.845, .004), (.76, .012), (.66, .022), (.56, .026), (.47, .030)]
    s.loops([[V(((.128 + g) * 1.12 * math.sin(q), -.012 - (.108 + g) * math.cos(q), z)) for q in t] + [V(((.120 + g) * 1.12 * math.sin(q), -.012 - (.100 + g) * math.cos(q), z)) for q in t[::-1]]
             for z, g in hem], UNDER, ["hips", "thigh_L", "thigh_R"])
    for sx in (-1, 1):
        s.loops([[on(rows, z, FRONT + sx * (.50 + w), g) for w, g in ((-.09, -.003), (-.09, .008), (.09, .008), (.09, -.003))] for z in np.linspace(1.04, 1.124, 9)], UNDER, ["chest"])
    s.part(lambda b: (cbox(b, facing((0, -.146, .655), (0, -1, .06)), (.15, .095, .012), TRIM, .004)), ["hips", "thigh_L", "thigh_R"])
    s.build(name + "_Body", arm)
    new_head(arm, "peach", {"width": .098, "nose": {"wide": 12, "size": .0125}, "mouth": {"wide": 18}, "brows": {"thick": 2.9, "arch": 1.6},
                            "hair": {"lumps": 1.35, "lump_size": 24, "thick": .013, "front": 51, "nape": -44}}, clips=True)      # a head of loose curls
    hands(arm)
    return arm


def wide_hat(s, straw, band):
    """Drizzle hat of the hanging terraces."""
    brim = Matrix.Translation((0, .004, 1.372)) @ Matrix.Rotation(-.10, 4, "X")                 # the hat sits above the brows and the ears
    s.part(lambda b: lathe(b, brim, [(.000, .122), (-.010, .200), (-.004, .204), (.010, .128), (.046, .114), (.066, .078), (.071, .012)], [straw], 36), ["head"])
    s.part(lambda b: lathe(b, brim, [(.010, .126), (.012, .132), (.028, .126), (.030, .114)], [band], 36), ["head"])


def townsperson(name="PellinTownsperson", hat=True):
    """Keeps the hanging terraces of Tidefall: lean, rain vest against the drizzle, wide hat, tall boots."""
    s, arm = Skin(mats("Townsperson", "cocoa", (.52, .47, .36), (.20, .30, .13), (.17, .20, .10), (.06, .17, .16), (.20, .33, .16))), rig(name)
    rows = wide(TORSO, .96, .96)
    body(s, rows, .95, "long", .29, .95)
    layer(s, rows, .64, .815, .005, LEGS)
    layer(s, rows, .895, 1.1355, .010, TRIM)                             # rain vest, closed at the neck
    panel(s, rows, .90, 1.10, .035, SHOE, ["spine", "chest"], .013, 12, 3)
    belt = [r for r in smooth(rows, 12) if .800 <= r[0] <= .835]
    s.loops([[V(((a + g) * math.cos(q), c + (b + g) * math.sin(q), z)) for q in turn(44)] for (z, a, b, c), g in ((belt[0], -.002), (belt[0], .008), (belt[-1], .008), (belt[-1], -.002))],
            SHOE, ["hips", "spine"], cap=False)
    s.part(lambda b: (cbox(b, facing((.128, -.030, .765), (.95, -.3, 0)), (.085, .11, .045), LEGS, .010), cbox(b, facing((.133, -.031, .800), (.95, -.3, 0)), (.090, .040, .052), SHOE, .008),
                      bar(b, (.142, -.055, .80), (.142, -.055, .87), .012, TOP), bar(b, (.147, -.030, .80), (.147, -.030, .85), .012, TRIM)), ["hips"])     # seed pouch, trowel and snips
    if hat:
        wide_hat(s, TOP, SHOE)
    s.build(name + "_Body", arm)
    new_head(arm, "cocoa", {"width": .090, "height": .101, "jaw": .80, "nose": {"wide": 10, "up": 11}, "brows": {"thick": 2.0, "arch": 3.2},
                            "hair": {"lumps": 0, "thick": .006, "front": 50, "nape": -40}}, clips=True)      # cropped close under the hat
    hands(arm)
    return arm


def elder(name="PellinElder"):
    """Forty years on cranes, now minds the harbour bell and everybody's business: long quilted coat, shawl, white knot of hair."""
    s, arm = Skin(mats("Elder", "plum", (.065, .20, .24), (.62, .55, .42), (.15, .12, .13), (.10, .060, .045), (.42, .12, .16))), rig(name)
    rows = wide(TORSO, 1.03, 1.05, .010)
    body(s, rows, 1.02, "long", .12)
    waist = next(r for r in smooth(rows, 12) if r[0] >= .80)
    skirt(s, (waist[0] + .02, waist[1] + .010, waist[2] + .012, waist[3]), .47, TOP, .024)
    panel(s, rows, .82, 1.10, .055, UNDER, ["hips", "spine", "chest"], .005, 12, 3)                 # coat edge and three toggles
    for z in (.86, .91, .955):
        p = on(rows, z, FRONT, .010)
        s.part(lambda b, p=p: bar(b, p + V((-.028, 0, 0)), p + V((.028, 0, 0)), .014, SHOE), ["spine", "chest"])
    rowsz = []                                                       # shawl round the shoulders, crossing low in front
    for u, g in ((0, -.002), (0, .012), (.15, .013), (.3, .012), (.45, .011), (.6, .010), (.75, .010), (.9, .010), (1, -.002)):
        low = [1.045 - .075 * max(-math.sin(q), 0) ** 4 - .035 * max(math.sin(q), 0) ** 2 for q in turn(44)]
        rowsz.append([on(rows, z + (1.1345 - z) * u, q, g) for z, q in zip(low, turn(44))])
    s.loops(rowsz, TRIM, TRUNK, cap=False)
    s.build(name + "_Body", arm)
    new_head(arm, "plum", {"height": .095, "jaw": .90, "mouth": {"smile": 3.8}, "brows": {"thick": 3.0, "el": 27, "arch": 1.2}, "eyes": {"open_up": 34},
                           "hair": {"lumps": .7, "lump_size": 30, "thick": .009, "front": 55, "temple": 40, "bun": .030}}, (.80, .79, .76), clips=True)      # a white knot at the back
    hands(arm)
    return arm


base = json.load(open(os.path.join(HERE, "movement_settings.json"), encoding="utf-8"))
PEOPLE = (("resident", resident, {**base, "stride": .98, "gesture_size": .9, "arm_out": 12, "hem_fix": .9}),
          ("townsperson", townsperson, {**base, "stride": 1.04, "cadence": .96, "bounce": 1.0, "gesture": "open", "gesture_size": 1.0, "arm_out": 14}),
          ("elder", elder, {**base, "stride": .74, "cadence": .82, "run_stride": .8, "bounce": .7, "sway": 1.0, "arm_swing": .6, "stoop": 9, "energy": .6, "gesture_size": .7, "arm_out": 12,
                            "toe_out": 13, "hem_fix": .9, "clips": {"Run": {"stoop": 12, "bounce": .7}, "Aim": {"energy": .6}}}))


def frozen(arm, turns, M, move=(0, 0, 0)):
    """Copies of a posed person for a picture."""
    pose(arm, turns, None, move)
    arm.matrix_world = M
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in [c for c in arm.children_recursive if c.type == "MESH"]:
        c = link(bpy.data.objects.new("cast", bpy.data.meshes.new_from_object(o.evaluated_get(dg))), None)
        c.matrix_world = o.matrix_world.copy()
        o.hide_render = True
        out.append(c)
    return out


def main():
    scene = start(240)
    rigs = {}
    for key, make, how in PEOPLE:
        arm = rigs[key] = make()
        body_clip(arm, "Greeting", [(1, stand()), (14, wave(0, 0)), (22, wave(1, 14)), (31, wave(-1, -12)), (40, wave(1, 14)), (50, wave(0, 0)), (70, stand())])
        pose(arm, {})
        path = os.path.join(OUT, f"pellin_{key}.glb")
        export(os.path.join("civilians", f"pellin_{key}"), arm)
        tally("pellin " + key, arm)
        move(path, path, how)
        write_tones(f"civilians/pellin_{key}")
        express(arm, smile=.6)
        print("BUILD OK movement", key)
    mate = crew()
    express(mate, smile=.5)
    cam = studio(scene, .7, False)
    hip = {**stand(1, 6), "upper_arm_R": [((0, -1, 0), 22)], "forearm_R": [((.7071, 0, -.7071), 20)]}
    if wanted("60_civilians"):
        everyone = []
        for arm, x, yaw, turns in ((rigs["resident"], -.98, 14, wave(1, 10) | {"upper_arm_R": stand()["upper_arm_R"], "forearm_R": stand()["forearm_R"], "hand_R": [], "shoulder_R": []}),
                                   (mate, -.32, 5, stand(1, -8)), (rigs["townsperson"], .34, -5, stand(0, 8)), (rigs["elder"], .98, -14, {**stand(0, 6), "chest": [(X, 7)], "neck": [(X, 4)]})):
            everyone += frozen(arm, turns, T(x) @ Matrix.Rotation(math.radians(yaw), 4, "Z"))
        look(cam, (0, -6.4, 1.05), (0, 0, .74), 66)
        render("60_civilians")
        for o in everyone:
            bpy.data.objects.remove(o)
    if wanted("61_civilians_home"):
        for o in list(bpy.data.objects):
            if o.name.startswith("Studio"):
                bpy.data.objects.remove(o)
        old = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "finders_wharf.glb"))
        bay = set(bpy.data.objects) - old
        bpy.context.view_layer.update()
        spot = next(o for o in bay if o.name.startswith("Bay_01_Interior"))
        pts = [spot.matrix_world @ v.co for v in spot.data.vertices]
        lo, hi = (V([f(p[k] for p in pts) for k in range(3)]) for f in (min, max))
        for o in bay:
            o.hide_render = o.type != "MESH" or is_data(o) or "Door" in o.name
        old = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "loose_change.glb"))
        cx = (lo.x + hi.x) / 2
        craft = set(bpy.data.objects) - old
        for o in craft:
            o.hide_render = o.type != "MESH" or is_data(o)
            if o.parent is None:
                o.matrix_world = T(cx + 3.2, lo.y + 4.0, -3.8 + 2.34) @ Matrix.Rotation(math.pi, 4, "Z")
        floor, y = -3.76, hi.y - 3.1
        net = bmesh.new()                                            # the job in hand: a cargo net across a crate
        cbox(net, T(cx - 2.2, y - .62, floor + .24), (1.25, .62, .48), CORAL, .04)
        for i in range(12):
            u = -.60 + i * 1.2 / 11
            tube(net, [(cx - 2.2 + u, y - .24, floor + .22 + .02 * math.sin(i * 2)), (cx - 2.2 + u, y - .32, floor + .50), (cx - 2.2 + u, y - .92, floor + .50), (cx - 2.2 + u, y - 1.0, floor + .10)], .010, MUST, 6, .04)
        for q in range(9):
            v = y - .32 - q * .60 / 8
            tube(net, [(cx - 2.82, v, floor + .505), (cx - 1.58, v, floor + .505)], .010, MUST, 6)
        finish(net, "WorkInHand", new_root("Prop"))
        mend = {**stand(0, 10), **pair(upper_arm=[(Y, 36), (X, -34)], forearm=[(TWIST, 30), (ELBOW, 52)], fingers=[(Y, 40)], fingertips=[(Y, 34)]), "chest": [(X, 8)], "head": [(X, 6), (Z, 12)]}
        frozen(rigs["resident"], mend, T(cx - 2.2, y, floor))
        for o in mate.children_recursive:
            o.hide_render = True
        frozen(mate, stand(1, -14), T(cx - .95, y + .15, floor) @ Matrix.Rotation(math.radians(-58), 4, "Z"))
        space(scene, .5)
        cam = scene.camera
        for dx, yy, e in ((-3, y + .5, 160), (3, y - .5, 130), (0, lo.y + 4, 240), (-3, y - 3.2, 130)):
            light("BayLamp", "AREA", e * 3.6, (1, .85, .68), (cx + dx, yy, 3.3), (0, 0, -1), size=2.4)
        light("Soft", "AREA", 130, (.90, .94, 1), (cx - 4.8, y - 3.9, floor + 2.4), V((2.6, 3.6, -1.4)), size=1.6)
        scene.render.resolution_x, scene.render.resolution_y = 1600, 900
        look(cam, (cx - 4.3, y - 4.3, floor + 1.45), (cx - 1.45, y - .3, floor + .86), 34)
        render("61_civilians_home")


if __name__ == "__main__":
    main()
