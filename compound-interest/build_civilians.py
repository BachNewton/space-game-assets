"""Builds three Ombrey who don't serve on the ship: a resident, a townsperson and an elder, on the crew's skeleton.

Run through the fleet queue:  run_blender.py build_civilians.py [--draft] [--only 60_civilians,61_civilians_home] [--no-build]
Writes civilians/ombrey_*.glb (twelve movement clips, Mouth_Talk and Blink) and renders 60 and 61.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ombrey  # noqa: E402
from ombrey import *  # noqa: E402,F403
from build_character import JACKET, MOVES  # noqa: E402

FRONT = -math.pi / 2
BOOT_ROWS = [(0, .049, .136, -.050, 2.4), (.014, .052, .141, -.050, 2.4), (.034, .052, .140, -.049, 2.4), (.060, .050, .122, -.038, 2.2), (.086, .048, .090, -.013, 2),
             (.116, .049, .066, .008, 2), (.17, .053, .060, .012, 2), (.21, .057, .063, .011, 2)]
SKIN_ROW = ("Ombrey skin", (.42, .13, .15), 0, .6)
RESIDENT = [SKIN_ROW, ("Cream linen", (.55, .47, .35), 0, .85), ("Ink apron", (.030, .058, .085), 0, .85), ("Ochre sash", (.48, .22, .045), 0, .8), ("Warm trousers", (.085, .065, .060), 0, .85),
            ("Tan shoes", (.17, .085, .042), 0, .6)]
TOWNSPERSON = [SKIN_ROW, ("Sand tunic", (.44, .35, .235), 0, .85), ("Rust vest", (.27, .070, .026), 0, .85), ("Quilt lining", (.60, .48, .30), 0, .85), ("Canyon trousers", (.115, .098, .060), 0, .85),
               ("Work boots", (.050, .028, .017), 0, .55), ("Brass", (.76, .47, .17), 1, .3)]
ELDER = [SKIN_ROW, ("Sage wool", (.165, .195, .165), 0, .9), ("Sage trim", (.095, .115, .098), 0, .9), ("Rose scarf", (.36, .085, .095), 0, .9), ("Grey trousers", (.075, .072, .080), 0, .85),
         ("Felt shoes", (.23, .155, .105), 0, .9)]


def rows(base, kx, ky, hem, belly=0.0):
    """The House jacket's outline made wider or narrower, cut off at a hem."""
    out = []
    for z, rx, ry, yc, sq in base:
        neck = min(max((z - 1.42) / .09, 0), 1)                   # the collar always fits the neck
        b = belly * max(1 - abs(z - 1.05) / .30, 0)
        out.append((z, rx * (kx + (1 - kx) * neck), ry * (ky + (1 - ky) * neck) + b * .5, yc - b * .5, sq))
    return [(hem, *row_at(out, hem)[1:])] + [r for r in out if r[0] > hem + .02]


def sheet(fig, body, zs, half, out, mat, bones, middle=FRONT, thick=.010, n=20, lift=lambda z, u: 0):
    """A layer of cloth over the body between two angles, closed all round. half(z) is its half width in radians."""
    loops = []
    for z in zs:
        ang = [middle + half(z) * (2 * k / n - 1) for k in range(n + 1)]
        outer = [surf(body, z, a, out + lift(z, abs(2 * k / n - 1))) for k, a in enumerate(ang)]
        loops.append(outer + [surf(body, z, a, out - thick) for a in reversed(ang)])
    fig.loops(loops, mat, bones)


def band(fig, body, z0, z1, out, mat, bones, sides=48):
    """A belt, sash or hem all the way round."""
    fig.loops([[surf(body, z, 2 * math.pi * k / sides, g) for k in range(sides)] for z, g in ((z0, -.006), (z0, out), (z1, out), (z1, -.006))], mat, bones, cap=False)


def collar(fig, mat, high=.052, wide=0.0):
    rings = []
    for h, g in ((0, .004), (.5, .006), (.93, .008), (1, .005), (1, -.001), (.4, -.003)):
        rings.append([Vector(((.0535 + g + wide) * math.cos(a), .015 + (.0545 + g + wide) * math.sin(a), 1.512 + high * (1 + .19 * math.sin(a)) * h)) for a in (math.radians(10 * k) for k in range(36))])
    fig.loops(rings, mat, ["chest", "neck"], cap=False)


def cloth_roll(fig, pts, wide, thick, mat, bones, sides=12, wrap=False):
    """A soft roll or strip through points; wide lies along the surface, thick away from the body axis."""
    pts, n, loops = [Vector(p) for p in pts], len(pts), []
    for i, p in enumerate(pts):
        a, b = (pts[i - 1], pts[(i + 1) % n]) if wrap else (pts[max(i - 1, 0)], pts[min(i + 1, n - 1)])
        t = (b - a).normalized()
        away = Vector((p.x, p.y, 0)).normalized()
        away = (away - t * away.dot(t)).normalized()
        side = t.cross(away)
        end = 1 if wrap else min(1, .35 + 2.2 * min(i, n - 1 - i) / n)
        loops.append([p + side * (wide * end * math.cos(2 * math.pi * k / sides)) + away * (thick * end * math.sin(2 * math.pi * k / sides)) for k in range(sides)])
    fig.loops(loops, mat, bones, wrap=wrap)


def limbs(fig, skin, sleeve, trouser, shoe, arm=1.0, leg=1.0, bare=False, cuff=None, shoe_top=.17, hem=.105, flare=1.0):
    for tag, sx in (("L", 1), ("R", -1)):
        d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        line = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
        a = arm
        top = [(-.060, .014, .012), (-.045, .034, .028), (-.01, .054, .046), (.05, .060 * a, .053 * a), (.15, .057 * a, .053 * a), (.25, .054 * a, .051 * a)]
        if bare:                                                   # sleeves rolled to just below the elbow
            fig.tube(o, d, top + [(UPPER, .053 * a, .051 * a), (.345, .052 * a, .049 * a)], sleeve, line)
            fig.tube(o, d, [(.325, .048, .046), (.327, .060 * a, .057 * a), (.345, .063 * a, .060 * a), (.367, .060 * a, .056 * a), (.370, .046, .043)], cuff, line[1:], per=2)
            fig.tube(o, d, [(.33, .042, .040), (.40, .040, .036), (.48, .033, .028), (.555, .027, .021)], skin, line[2:])
        else:
            fig.tube(o, d, top + [(UPPER, .051 * a, .050 * a), (.37, .053 * a, .049 * a), (.48, .048 * a, .044 * a), (.553, .046 * a, .040 * a)], sleeve, line)
            fig.tube(o, d, [(.516, .040, .034), (.518, .049 * a, .043 * a), (.556, .049 * a, .043 * a), (.558, .036, .030)], cuff, line[2:], per=1)
        bare_hand(fig, tag, skin)
        x = sx * (HIP_X + .003)
        fig.stack([(hem, .064 * flare, .070 * flare, .012), (hem + .02, .066 * flare, .073 * flare, .011), (.26, .066 * flare * leg, .072 * flare * leg, .010), (.40, .067 * leg, .073 * leg, .004), (KNEE, .069 * leg, .074 * leg, -.002),
                   (.65, .081 * leg, .087 * leg, 0), (.80, .094 * leg, .104 * leg, .002), (.95, .080, .100, .002)], trouser, [f"thigh_{tag}", f"shin_{tag}"], x=x, sides=24)
        fig.stack([r for r in BOOT_ROWS if r[0] <= shoe_top], shoe, [f"shin_{tag}", f"foot_{tag}"], x=sx * (HIP_X + .006), sides=28)


def resident(fig):
    """Keeps the kitchen of the House gallery: rolled sleeves, a long apron and a tied sash."""
    SKIN, LINEN, APRON, SASH, TROUSER, SHOE = range(6)
    body = rows(JACKET, .87, .86, .735)
    fig.stack(body, LINEN, SKIRT, sides=48, per=4)
    band(fig, body, .737, .760, .006, LINEN, SKIRT)
    collar(fig, LINEN, .030)
    sheet(fig, body, [.752 + (1.10 - .752) * i / 14 for i in range(15)], lambda z: 1.38, .014, APRON, SKIRT, thick=.012, n=30)
    band(fig, body, 1.080, 1.142, .021, SASH, ["hips", "spine"])
    side = FRONT - .95                                             # knot on the right hip, two short ends
    k = surf(body, 1.108, side, .026)
    fig.blob(k, (.020, .020, .026), SASH, ["hips", "spine"], Matrix.Rotation(side, 4, "Z"))
    for da, low in ((-.07, .93), (.09, .97)):
        cloth_roll(fig, [surf(body, 1.105 + (low - 1.105) * i / 8, side + da * min(i / 3, 1), .026 + .004 * math.sin(i)) for i in range(9)], .021, .005, SASH, SKIRT)
    limbs(fig, SKIN, LINEN, TROUSER, SHOE, arm=.95, leg=.94, bare=True, cuff=LINEN)


def townsperson(fig):
    """A weigher from the quays: broad, in a quilted vest open at the front, wide trousers and a belt pouch."""
    SKIN, TUNIC, VEST, LINING, TROUSER, BOOT, BRASS = range(7)
    body = rows(JACKET, 1.04, 1.03, .745, .012)
    fig.stack(body, TUNIC, SKIRT, sides=48, per=4)
    band(fig, body, .747, .770, .005, TUNIC, SKIRT)
    collar(fig, TUNIC, .040)
    band(fig, body, 1.045, 1.095, .009, BOOT, ["hips", "spine"])
    c = surf(body, 1.07, FRONT, .010)
    fig.ring(c, Vector((0, -1, 0)), [(.012, -.004), (.026, -.004), (.026, .005), (.012, .005)], BRASS, ["hips", "spine"], sides=8, wide=Vector((1, 0, 0)))
    gap = lambda z: math.pi - (.50 - .16 * max(z - 1.40, 0) / .1)
    zs = [.935 + (1.510 - .935) * i / 24 for i in range(25)]
    sheet(fig, body, zs, gap, .019, VEST, SKIRT, middle=-FRONT, thick=.016, n=44, lift=lambda z, u: .0035 * abs(math.sin((z - .935) / .0821 * math.pi)) ** .5 * min(max((1.38 - z) / .05, 0), 1))        # quilted in rows
    for s in (-1, 1):                                              # bound front edges
        cloth_roll(fig, [surf(body, z, -FRONT + s * gap(z), .014) for z in zs], .011, .012, LINING, SKIRT)
    a = FRONT + .34                                                # pouch for the test weights, on the belt inside the vest's edge
    p = surf(body, 1.005, a, .024)
    n = (surf(body, 1.005, a, .06) - p).normalized()
    M = Matrix.Translation(p) @ n.to_track_quat("-Y", "Z").to_matrix().to_4x4()
    fig.block(M, (.070, .034, .084), BOOT, ["hips"], .010)
    fig.block(M @ Matrix.Translation((0, -.018, .021)), (.074, .010, .044), LINING, ["hips"], .004)
    limbs(fig, SKIN, TUNIC, TROUSER, BOOT, arm=1.06, leg=1.05, cuff=TUNIC, shoe_top=.22, hem=.15, flare=1.16)


def elder(fig):
    """Retired from trading, teaches the children to weigh: a long wool coat, a scarf and felt shoes."""
    SKIN, WOOL, TRIM, SCARF, TROUSER, SHOE = range(6)
    body = rows([(.55, .240, .196, .004, 2.3), (.62, .243, .197, .004, 2.3), *JACKET], .94, .97, .60, .012)
    fig.stack(body, WOOL, SKIRT, sides=48, per=4)
    band(fig, body, .602, .640, .006, TRIM, SKIRT)
    collar(fig, WOOL, .034)
    zs = [.603 + (1.49 - .603) * i / 26 for i in range(27)]
    sheet(fig, body, zs, lambda z: .085, .007, TRIM, SKIRT, middle=FRONT + .02, thick=.010, n=6)
    loop = []                                                      # scarf: one soft turn round the collar, one end in front, one behind
    for k in range(40):
        t = 2 * math.pi * k / 40
        loop.append(Vector((.086 * math.cos(t), .014 + .086 * math.sin(t), 1.530 + .008 * math.sin(t) + .005 * math.sin(2 * t))))
    cloth_roll(fig, loop, .027, .021, SCARF, ["chest"], 14, True)
    cloth_roll(fig, [surf(body, 1.50 - .27 * i / 12, FRONT + .30 + .05 * i / 12, .020 - .010 * min(i / 4, 1)) for i in range(13)], .046, .010, SCARF, ["spine", "chest"])
    limbs(fig, SKIN, WOOL, TROUSER, SHOE, arm=.96, leg=.90, cuff=TRIM)


# one color of skin for all Ombrey, only a little lighter or darker; each face is one person's own
PEOPLE = {
    "resident": dict(dress=resident, palette=RESIDENT, size=.965, look={"skin": (.50, .185, .195), "hair_color": (.74, .60, .42), "width": .064, "jaw": .88, "hair": {"bun": .034, "bun_el": 18, "thick": .011, "front": 52}, "nose": {"size": .0165}, "brows": {"thick": .8}},
                     tone="light", moves={"stride": .95, "cadence": 1.0, "bounce": .9, "energy": 1.05, "gesture": "precise", "gesture_size": 1.1, "seat_height": .48, "clips": {"Talk": {"arm_out": 27}}}),
    "townsperson": dict(dress=townsperson, palette=TOWNSPERSON, size=1.0, look={"skin": (.33, .092, .110), "hair_color": (.52, .45, .36), "width": .071, "jaw": .98, "hair": {"lumps": .9, "lump_size": 26, "thick": .014, "front": 46, "side": 4}, "nose": {"size": .0192, "wide": 8.1}, "brows": {"thick": 1.6}, "mouth": {"wide": 12}},
                        tone="dark", moves={"stride": 1.0, "cadence": .92, "bounce": .9, "sway": 1.2, "energy": 1.0, "gesture": "restrained", "seat_height": .50, "clips": {"Talk": {"arm_out": 24}, "Sit": {"arm_out": 20}, "Stand_Up": {"arm_out": 20}}}),
    "elder": dict(dress=elder, palette=ELDER, size=.925, look={"hair_color": (.90, .88, .84), "width": .0635, "hair": {"thick": .006, "front": 57, "temple": 55, "bun": .020, "bun_el": -14}, "brows": {"el": 15.2, "thick": 1.3}, "nose": {"size": .0193}, "mouth": {"wide": 10.4}, "eyes": {"open_up": 12}},
                  tone="mid", moves={"stride": .74, "cadence": .84, "bounce": .55, "stoop": 9, "head_pitch": -3, "energy": .6, "arm_swing": .55, "run_stride": .7, "gesture": "precise", "seat_height": .46, "clips": {}}),
}


HOME = [("civilians/ombrey_resident.glb", "Talk", 40, (1.55, .30, 0), 40), ("ombrey_crew.glb", "Sit", 50, "Seat_04", 0)]
HOME_VIEW = (-.75, -2.75, 1.62), (2.25, -.05, 1.0), 26


def make(name):
    """One person in the rest pose, scaled to their own height: armature, meshes with the head last, hand sockets."""
    who = PEOPLE[name]
    fig = Figure([material(*m) for m in who["palette"]])
    who["dress"](fig)
    arm, pieces = fig.build(f"Ombrey_{name.title()}", "OmbreyRig")
    k = who["size"]
    for ob in pieces:
        ob.data.transform(Matrix.Scale(k, 4))
    activate(arm)
    bpy.ops.object.mode_set(mode="EDIT")
    for b in arm.data.edit_bones:
        b.use_connect = False
    ends = {b.name: (b.head * k, b.tail * k) for b in arm.data.edit_bones}
    for b in arm.data.edit_bones:
        b.head, b.tail = ends[b.name]
    bpy.ops.object.mode_set(mode="OBJECT")
    skin = next(m for m in pieces[0].data.materials if m.name.startswith("Ombrey skin"))
    pieces.append(add_head(arm, who["tone"], who["look"], TOP * k, CHIN * k, skin=skin))
    socks = []
    for t in "RL":
        m = hold_frame(t)
        m.translation *= k
        socks.append(socket(f"Hand_{t}", arm, f"hand_{t}", matrix=m))
    return arm, pieces, socks


def build_all():
    import movement
    os.makedirs(os.path.join(HERE, "civilians"), exist_ok=True)
    for name, who in PEOPLE.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.render.fps = 30
        arm, pieces, socks = make(name)
        out = os.path.join(HERE, "civilians", f"ombrey_{name}.glb")
        export(out, [arm, *pieces, *socks], 121)
        write_tones(out)
        print("BUILD OK", name, "triangles", tris(pieces), "height", round(max((o.matrix_world @ v.co).z for o in pieces for v in o.data.vertices), 3))
        movement.build(out, out, {**MOVES, **who["moves"]})


def put(root, M):
    holder = bpy.data.objects.new("At", None)
    bpy.context.collection.objects.link(holder)
    top = root
    while top.parent:
        top = top.parent
    top.parent = holder
    holder.matrix_world = M


def pictures(draft, only):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    from render_scenes import bring, play
    if "60_civilians" in only:
        cam = studio(draft)
        for (path, clip, f), x, turn in zip((("civilians/ombrey_resident.glb", "Talk", 40), ("ombrey_crew.glb", "Idle", 20), ("civilians/ombrey_townsperson.glb", "Idle", 50), ("civilians/ombrey_elder.glb", "Idle", 30)),
                                            (-1.42, -.47, .50, 1.42), (10, 4, -4, -10)):
            obs, clips = bring(path)
            root = next(o for o in obs if o.type == "ARMATURE")
            play(clips, clip, f)
            put(root, Matrix.Translation((x, 0, 0)) @ Matrix.Rotation(math.radians(turn), 4, "Z"))
        shoot(cam, os.path.join(HERE, "renders", "60_civilians.png"), (0, -6.4, 1.35), (0, 0, .97), 58, (1600, 900))
    if "61_civilians_home" in only:                  # the resident brings tea to a friend in the ship's medical bay
        bpy.ops.wm.read_factory_settings(use_empty=True)
        cam = studio(draft)
        for o in list(bpy.data.objects):
            if o.type == "LIGHT" or o.name.startswith("StudioFloor"):
                bpy.data.objects.remove(o)
        bpy.context.scene.world.node_tree.nodes["Background"].inputs[1].default_value = .35
        bay, _ = bring("compound_interest_medical_bay.glb")
        for y in (-5.2, -1.7, 1.8, 5.3):
            for x in (-2.7, .45, 3.1):
                area((x, y, 2.66), 52, 1.3, (1, .88, .72), (x, y, 0))
        for path, clip, f, mark, turn in HOME:
            obs, clips = bring(path)
            play(clips, clip, f)
            M = next(o for o in bay if o.name == mark).matrix_world.copy() if isinstance(mark, str) else Matrix.Translation(mark)
            back = .401 if clip == "Sit" else 0      # Sit ends with the hips this far behind the starting point
            put(next(o for o in obs if o.type == "ARMATURE"), M @ Matrix.Rotation(math.radians(turn), 4, "Z") @ Matrix.Translation((0, -back, 0)))
        shoot(cam, os.path.join(HERE, "renders", "61_civilians_home.png"), *HOME_VIEW, (1600, 900))


if __name__ == "__main__":
    ONLY = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else ("60_civilians", "61_civilians_home")
    if "--no-build" not in sys.argv:
        build_all()
    pictures("--draft" in sys.argv, ONLY)
