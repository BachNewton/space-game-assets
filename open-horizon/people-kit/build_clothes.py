"""Builds the clothes of the people kit into clothes/: the crew uniform with voyage marks, the field outfit with its gear, and
the three civilian outfits. The cuts are those of the finished characters, with a lighter mesh, because a game shows many people.

    python ../../tools/run_blender.py build_clothes.py        then       python ../../tools/run_blender.py build_kit.py spec.json
"""
import os
import sys

HERE_KIT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE_KIT))
import build_character  # noqa: E402
from build_civilians import PEOPLE, collar, garment, panel  # noqa: E402
from marowen import *  # noqa: F403,E402

JACKET = [(.900, .204, .150, .003), (.930, .222, .164, .003), (.985, .225, .163, .002), (1.06, .212, .152, 0), (1.15, .214, .150, -.002), (1.24, .222, .150, -.002),
          (1.31, .222, .143, 0), (1.365, .197, .121, .006), (1.405, .131, .093, .013), (1.434, .070, .070, .017)]


class Light(Body):
    """The same shapes with fewer rows and sides."""

    def stack(self, rows, mat, bones, x=0.0, sides=32, per=4, cap=True):
        super().stack(rows, mat, bones, x, max(16, int(sides * .8)), max(1, per - 1 - (per > 3)), cap)

    def tube(self, origin, direction, rows, mat, bones, wide=(0, 1, 0), sides=20, per=3, cap=True):
        super().tube(origin, direction, rows, mat, bones, wide, max(9, int(sides * .8)), max(1, per - 1), cap)


CHEST, TRUNK = ["chest"], ["hips", "spine", "chest"]


def export(rig, name):
    os.makedirs(os.path.join(HERE_KIT, "clothes"), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in (rig, *rig.children_recursive):
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE_KIT, "clothes", name + ".glb"), export_format="GLB", use_selection=True, export_animations=False, export_apply=False)
    print("CLOTHES", name, {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in rig.children_recursive if o.type == "MESH"})


def strap(b, rows, path, half, lift, mat, bones, per=5):
    """Webbing lying on the body along (degrees, height) points."""
    fine = catmull(path, per)
    loops = []
    for i, (a, z) in enumerate(fine):
        (a0, z0), (a1, z1) = fine[max(i - 1, 0)], fine[min(i + 1, len(fine) - 1)]
        t = Vector(((a1 - a0) * .0032, z1 - z0)).normalized()
        n = Vector((-t.y, t.x)) * half
        loops.append([surf(rows, z + n.y * k, rad(a + n.x * k / .0032), g) for k, g in ((-1, .001), (-1, lift), (1, lift), (1, .001))])
    b.skin(loops, mat, bones)


def outward(rows, ang, z, off):
    """Frame on the body: -Y points outward, Z up."""
    p, q = surf(rows, z, rad(ang), off), surf(rows, z, rad(ang), off + .01)
    m = Vector((q.x - p.x, q.y - p.y, 0)).to_track_quat("-Y", "Z").to_matrix().to_4x4()
    m.translation = p
    return m


def uniform():
    b = Light()
    build_character.dress(b)
    rig, _ = b.build("Uniform", build_character.crew_materials())
    mark = material("Voyage mark", (.62, .36, .06), .3, .45)
    for i in range(3):                                               # one bar for every long voyage, below the emblem
        m = Body()
        a = -60 + (i - 1) * 6.2
        m.skin([[surf(TORSO, 1.222 + dz, rad(a + da), g) for da, g in ((-2.2, -.002), (-2.2, .0048), (2.2, .0048), (2.2, -.002))] for dz in (-.0045, .0045)], 0, CHEST)
        r2, bar = m.build(f"RankBar_{i + 1}", [mark])
        bar.parent = rig
        next(x for x in bar.modifiers if x.type == "ARMATURE").object = rig
        bpy.data.objects.remove(r2)
    export(rig, "uniform")


SKIN, SHELL, YOKE, TROUSER, BOOT, KNIT, PACK, WEB, POUCH, BUCKLE, LAMP, GLOW, HAT, CORD, LINE = range(15)


def wardrobe():
    return [material("Skin", (.55, .22, .08), .0, .60), material("Shell", (.72, .27, .03), .0, .55), material("Yoke", (.70, .58, .40), .0, .75), material("Field trousers", (.12, .10, .075), .0, .85),
            material("Field boots", (.085, .045, .025), .0, .65), material("Knit", (.70, .62, .48), .0, .90), material("Pack canvas", (.30, .22, .12), .0, .85), material("Pack webbing", (.09, .065, .045), .0, .80),
            material("Pouch leather", (.17, .075, .03), .0, .60), material("Pouch buckle", (.62, .36, .06), .8, .35), material("Lamp body", (.10, .09, .08), .3, .45), material("Lamp glow", (1, .75, .42), .0, .30, 6.0),
            material("Hat cloth", (.62, .42, .14), .0, .85), material("Hat cord", (.10, .065, .04), .0, .75), material("Landing line", (.78, .45, .12), .0, .80)]


def field(b):
    """Made for stepping out of a boat or a shuttle into weather: a short hooded shell, roomy trousers, tall boots."""
    b.stack(JACKET, SHELL, TRUNK, sides=44, per=4)
    b.band(JACKET, .902, .936, .0045, YOKE, TRUNK, 44)               # drawn-in hem
    garment(b, JACKET, 1.302, 1.412, 7, .003, .005, lambda z: 11, YOKE, CHEST, 44)                                           # rain yoke
    panel(b, JACKET, .940, 1.395, 14, -96, -80, 4, .005, .006, YOKE, TRUNK)                                                  # storm flap
    for a0, a1 in ((-148, -116), (-64, -32)):                        # deep hand pockets with flaps
        panel(b, JACKET, .955, 1.045, 4, a0, a1, 8, .002, .006, SHELL, TRUNK)
        panel(b, JACKET, 1.030, 1.056, 2, a0 - 1, a1 + 1, 8, .006, .006, YOKE, TRUNK)
    panel(b, JACKET, 1.185, 1.262, 4, -68, -46, 6, .002, .005, SHELL, CHEST)                                                 # chart pocket
    panel(b, JACKET, 1.250, 1.272, 2, -69, -45, 6, .005, .005, YOKE, CHEST)
    loops = []                                                       # the hood, folded down behind the neck
    for i in range(29):
        u = i / 28
        q, back = rad(-58 + 296 * u), math.sin(math.pi * u) ** 1.5
        w, h, r = .011 + .021 * back, .012 + .025 * back, .080 + .022 * back
        if i in (0, 28):
            w, h = w * .3, h * .3
        c, out = Vector((r * math.cos(q), .0175 + r * math.sin(q), 1.420 + .012 * back)), Vector((math.cos(q), math.sin(q), 0))
        loops.append([c + out * (w * math.cos(k) * (1 + .5 * back * (math.sin(k) < 0))) + Vector((0, 0, h * math.sin(k) * (1 + .4 * back * (math.sin(k) < 0)))) for k in [2 * math.pi * j / 14 for j in range(14)]])
    b.skin(loops, SHELL, CHEST)
    collar(b, KNIT, .030, .009)
    b.stack([(.775, .150, .110, .004), (.80, .188, .128, .004), (.85, .204, .144, .003), (.90, .204, .146, .002), (.95, .194, .138, .002)], TROUSER, ["hips", "thigh_L", "thigh_R"], sides=36, per=3)
    for tag, sx in (("L", 1), ("R", -1)):
        o, d = Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z)), Vector((sx * ARM_DIR.x, 0, ARM_DIR.z))
        arm, fore = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"], [f"forearm_{tag}"]
        b.tube(o, d, [(-.060, .028, .026), (-.034, .055, .050), (0, .067, .063), (.05, .069, .064), (.14, .066, .062), (.23, .062, .059), (.275, .061, .058), (.33, .061, .058), (.43, .056, .053), (.480, .050, .047)], SHELL, arm)
        b.tube(o, d, [(.452, .046, .043), (.455, .0585, .0555), (.482, .0560, .0530), (.485, .042, .039)], YOKE, fore, per=1)
        b.tube(o, d, [(.470, .040, .037), (.500, .0400, .0370), (.520, .0385, .0355), (.523, .030, .027)], KNIT, fore, per=1)
        hand(b, tag, SKIN)
        x, leg = sx * .114, [f"thigh_{tag}", f"shin_{tag}"]
        rows = [(.235, .066, .070, .011), (.262, .084, .088, .010), (.32, .086, .092, .008), (.40, .083, .090, .004), (.485, .082, .089, -.001), (.63, .090, .097, 0), (.77, .097, .108, .002), (.90, .084, .100, .002)]
        b.stack(rows, TROUSER, leg, x=x, sides=24, per=3)
        side = 0 if sx > 0 else 180
        for z0, z1, n, mid, half, grow, bones, mat in ((.415, .555, 6, -90, 52, .0045, leg, YOKE), (.640, .755, 4, side, 42, .0065, leg[:1], TROUSER), (.742, .766, 1, side, 44, .0100, leg[:1], YOKE)):   # knees, thigh pockets
            loops = []
            for i in range(n + 1):
                z = z0 + (z1 - z0) * i / n
                a = [rad(mid - half + 2 * half * k / 10) for k in range(11)]
                loops.append([surf(rows, z, q, grow) + Vector((x, 0, 0)) for q in a] + [surf(rows, z, q, -.003) + Vector((x, 0, 0)) for q in reversed(a)])
            b.skin(loops, mat, bones)
        foot = [f"shin_{tag}", f"foot_{tag}"]
        b.stack([(.014, .058, .137, -.044), (.036, .060, .138, -.043), (.066, .057, .121, -.033), (.094, .054, .092, -.011), (.125, .056, .072, .008), (.19, .060, .067, .012), (.262, .068, .074, .010), (.285, .068, .074, .010)], BOOT, foot, x=sx * .120, sides=26, per=3)
        b.stack([(0, .060, .140, -.044), (.004, .064, .145, -.044), (.022, .064, .145, -.044), (.026, .058, .137, -.044)], YOKE, [f"foot_{tag}"], x=sx * .120, sides=28, per=1)   # pale crepe sole
        for z in (.150, .205):                                       # boot straps
            b.stack([(z, .050, .058, .010), (z + .001, .0645, .0755, .010), (z + .019, .0655, .0755, .010), (z + .020, .050, .058, .010)], YOKE, [f"shin_{tag}"], x=sx * .120, sides=24, per=1)


def gear(b):
    # pack: soft bag, lid, rolled shelter underneath, shoulder straps
    b.block(T((0, .222, 1.185)), (.270, .125, .330), PACK, CHEST, .030)
    b.block(T((0, .228, 1.335)), (.285, .140, .050), WEB, CHEST, .016)
    b.block(T((0, .292, 1.150)), (.170, .040, .160), PACK, CHEST, .014)
    b.tube(Vector((-.175, .232, .968)), (1, 0, 0), [(0, .020, .020), (.004, .046, .046), (.346, .046, .046), (.350, .020, .020)], PACK, CHEST, sides=16, per=1)
    for x in (-.10, .10):
        b.tube(Vector((x - .012, .232, .968)), (1, 0, 0), [(0, .040, .040), (.002, .0495, .0495), (.022, .0495, .0495), (.024, .040, .040)], WEB, CHEST, sides=16, per=1)
    for s in (1, -1):
        m = lambda a: a if s > 0 else -180 - a
        strap(b, JACKET, [(m(a), z) for a, z in ((56, 1.085), (30, 1.068), (0, 1.062), (-26, 1.082), (-44, 1.15), (-55, 1.24), (-54, 1.32), (-40, 1.372), (0, 1.397), (40, 1.372), (54, 1.32))], .015, .013, WEB, CHEST)
    # belt with three pouches
    b.band(JACKET, 1.012, 1.046, .0135, POUCH, ["hips", "spine"], 44)
    for a, w in ((-122, .085), (-58, .070), (52, .095)):
        m = outward(JACKET, a, .985, .026)
        b.block(m, (w, .046, .090), POUCH, ["hips"], .010)
        b.block(m @ T((0, -.006, .034)), (w + .006, .048, .030), POUCH, ["hips"], .006)
        b.block(m @ T((0, -.032, .020)), (.014, .008, .020), BUCKLE, ["hips"], .002)
    # lamp clipped high on the left breast, looking ahead
    m = outward(JACKET, -47, 1.312, .024)
    m = T(m.translation)
    b.block(m @ T((0, .006, 0)), (.040, .030, .052), LAMP, CHEST, .006)
    b.tube(m @ Vector((0, .002, .006)), (0, -1, 0), [(0, .016, .016), (.004, .0225, .0225), (.030, .0245, .0245), (.034, .020, .020)], LAMP, CHEST, (1, 0, 0), sides=16, per=1)
    b.tube(m @ Vector((0, -.026, .006)), (0, -1, 0), [(0, .012, .012), (.004, .0190, .0190), (.0095, .0170, .0170), (.011, .006, .006)], GLOW, CHEST, (1, 0, 0), sides=16, per=1)
    # rain hat, brim longer behind
    loops = []
    for s, z, brim in ((.03, 1.792, 0), (.36, 1.791, 0), (.66, 1.783, 0), (.86, 1.765, 0), (.965, 1.735, 0), (1.0, .004, 1), (1.18, -.004, 1), (1.42, -.020, 1), (1.43, -.025, 1), (1.17, -.010, 1), (.975, -.003, 1),
                       (.935, 1.730, 0), (.835, 1.757, 0), (.64, 1.773, 0), (.03, 1.782, 0)):
        row = []
        for k in range(36):
            q = 2 * math.pi * k / 36
            back = .5 + .5 * math.sin(q)
            wide = s if s <= 1 else 1 + (s - 1) * (.85 + .45 * back)
            zz = z if not brim else 1.683 - .014 * back + z * (.8 + .5 * back)
            row.append(Vector((.111 * wide * math.cos(q), .008 + .124 * wide * math.sin(q), zz)))
        loops.append(row)
    b.skin(loops, HAT, ["head"])
    b.skin([[Vector((.111 * (s + .002) * math.cos(q), .008 + .124 * (s + .002) * math.sin(q), 1.683 - .007 * (1 + math.sin(q)) + dz)) for q in [2 * math.pi * k / 36 for k in range(36)]]
            for s, dz in ((.98, .005), (1.035, .007), (1.025, .020), (.96, .022))], CORD, ["head"], cap=False)
    # landing line: a coil on the hip, ready to throw to whoever is ashore
    m = outward(JACKET, 142, .930, .024)
    for i, (r, off) in enumerate(((.066, 0), (.070, -.013), (.063, -.025))):
        b.skin([[m @ (Vector((r * math.cos(q) * .82, off, r * math.sin(q))) + Vector((math.cos(q) * .0068 * math.cos(k), .0068 * math.sin(k), math.sin(q) * .0068 * math.cos(k)))) for q in [2 * math.pi * j / 20 for j in range(20)]]
                for k in [2 * math.pi * j / 6 for j in range(7)]], LINE, ["hips"], cap=False)
    b.block(m @ T((0, -.012, .066)), (.022, .046, .034), LINE, ["hips"], .005)


if __name__ == "__main__":
    reset()
    uniform()
    reset()
    build_character.CREW.clear()
    b = Light()
    field(b)
    gear(b)
    rig, _ = b.build("Field", wardrobe())
    export(rig, "field")
    for name, p in PEOPLE.items():
        reset()
        b = Light()
        p["dress"](b)
        rig, _ = b.build(name.title(), [material(n, c, .0, .8) for n, c in zip(("Skin", "Tunic", "Overgarment", "Trousers", "Shoes", "Trim"), ((.5, .2, .1), *p["colors"]))])
        export(rig, name)
