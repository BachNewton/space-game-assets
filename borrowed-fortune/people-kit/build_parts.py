"""Builds the clothes and gear of the Pellin people kit that no finished character wears yet, into people-kit/parts/.

Run:  python run_blender.py build_parts.py      then  python run_blender.py people_kit.py spec.json

Clothes: dungarees, waistcoat and sash, landfall coat (field outfit), and the terrace gardener without the hat.
Gear: salvage pack with lamp, belt pouches, tool roll, wide hat, bobble cap. Each piece rides on one bone.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from build_civilians import *                    # noqa: E402,F403
from face import Head                            # noqa: E402

JOB, METAL_ = 6, 7
CLOTH = dict(cream=(.55, .50, .42), coral=(.55, .17, .13), mustard=(.58, .33, .055), turquoise=(.085, .30, .29), dark=(.035, .032, .032), slate=(.09, .13, .17),
             steel=(.40, .40, .38), kelp=(.12, .17, .08), plum=(.20, .06, .12))


def dress(tag, top, under, legs, shoe, trim):
    m = mats(tag, "brick", *[CLOTH[c] for c in (top, under, legs, shoe, trim)])
    return m + [material(f"{tag} job patch", CLOTH["coral"], 0, .8), material(f"{tag} buckles", CLOTH["steel"], .85, .4)]


def ring(s, rows, z0, z1, grow, mat, bones):
    """A band of cloth or webbing right round the trunk."""
    r = [q for q in smooth(rows, 14) if z0 <= q[0] <= z1]
    r = [(r[0], -.002), *[(q, grow) for q in r], (r[-1], -.002)]
    s.loops([[V(((a + g) * math.cos(t), c + (b + g) * math.sin(t), z)) for t in turn(44)] for (z, a, b, c), g in r], mat, bones, cap=False)


def strap(s, rows, path, half, grow, mat, bones, n=14):
    """Webbing lying on the trunk through (angle from the front, height) points; half is its half width in radians."""
    pts = smooth([(a, z, 0, 0) for a, z in path], max(2, n // (len(path) - 1)))
    s.loops([[on(rows, p[1], FRONT + p[0] + w, g) for w, g in ((-half, -.003), (-half, grow), (0, grow + .001), (half, grow), (half, -.003))] for p in pts], mat, bones)


def cuffs(s, z, r, mat):
    """Turned-up trouser ends, or turned-down boot tops."""
    for t, sx in (("L", 1), ("R", -1)):
        s.loops([[V((sx * .080 + (.044 + g + r) * math.cos(a), .007 + (.048 + g + r) * math.sin(a), h)) for a in turn(24)] for h, g in ((z, -.004), (z + .001, .006), (z + .034, .006), (z + .035, -.004))],
                mat, [f"shin_{t}"], cap=False)


def dungarees():
    """The deck hand's favorite: knitted shirt, bib with a job patch, turned-up legs."""
    s, arm = Skin(dress("Dungaree", "mustard", "cream", "slate", "dark", "coral")), rig("Dungarees")
    body(s, TORSO, 1.04, "elbow", .15, 1.08)
    layer(s, TORSO, .64, .872, .006, LEGS)
    panel(s, TORSO, .862, 1.040, .56, LEGS, ["spine", "chest"], .007)
    strap(s, TORSO, [(math.pi, .862), (math.pi, .93)], .30, .007, LEGS, ["spine", "chest"], 4)
    for sx in (-1, 1):
        strap(s, TORSO, [(sx * .44, 1.02), (sx * .50, 1.07), (sx * .62, 1.112)], .10, .010, LEGS, ["chest"])
        strap(s, TORSO, [(math.pi - sx * .12, .90), (math.pi - sx * .34, 1.0), (math.pi - sx * .52, 1.07), (math.pi - sx * .64, 1.112)], .085, .010, LEGS, ["spine", "chest"])
        s.part(lambda b, p=on(TORSO, 1.022, FRONT + sx * .44, .012): cbox(b, facing(p, (sx * .42, -1, 0)), (.024, .020, .008), METAL_, .003), ["chest"])
    s.loops([[on(TORSO, z, FRONT + a, g) for a, g in ((-.30, .004), (-.30, .011), (0, .012), (.30, .011), (.30, .004))] for z in np.linspace(.925, .995, 6)], JOB, ["spine", "chest"])
    cuffs(s, .130, .010, UNDER)
    s.build("Dungarees_Body", arm)
    return arm


def waistcoat():
    """For whoever does the talking: loose shirt, open waistcoat, broad sash with its end hanging, baggy trousers in tall boots."""
    s, arm = Skin(dress("Waistcoat", "cream", "coral", "plum", "dark", "turquoise")), rig("Waistcoat")
    body(s, TORSO, 1.10, "elbow", .27, 1.0)
    layer(s, TORSO, .64, .815, .005, LEGS)
    gap = .30
    a = np.linspace(gap, 2 * math.pi - gap, 40)
    rows = [(z, g) for z, g in ((.845, -.002), *[(z, .009) for z in np.linspace(.846, 1.118, 14)], (1.119, -.002))]
    s.loops([[on(TORSO, z, FRONT + q + (.16 * ease_in((z - 1.0) / .12) * (1 if q < math.pi else -1) * max(0, 1 - min(q, 2 * math.pi - q) / 1.2)), g) for q in a] + [on(TORSO, z, FRONT + q, -.004) for q in (a[-1], a[0])] for z, g in rows],
            TRIM, TRUNK, cap=True)
    cuffs(s, .245, .010, SHOE)
    ring(s, TORSO, .800, .866, .015, UNDER, ["hips", "spine"])
    s.part(lambda b: cbox(b, facing(on(TORSO, .832, FRONT + .95, .018), (.8, -.6, 0)), (.040, .048, .022), UNDER, .008), ["hips"])
    s.loops([[V((x + w * .82, y - .012 + w * .57 + d * .5, z)) for w, d in ((-.022, -.010), (.022, -.010), (.022, .006), (-.022, .006))] for x, y, z in ((.112, -.078, .825), (.124, -.089, .77), (.130, -.093, .70), (.133, -.095, .655))],
            UNDER, ["hips", "thigh_L"])
    for z in (.90, .945, .99):
        s.part(lambda b, p=on(TORSO, z, FRONT + .40, .011): cbox(b, facing(p, (.4, -1, 0)), (.013, .013, .006), METAL_, .003), ["spine", "chest"])
    s.loops([[on(TORSO, 1.030 + .021 * math.sin(b), FRONT + .66 + .17 * math.cos(b), g) for b in turn(16)] for g in (.004, .0125)], JOB, ["chest"])
    s.build("Waistcoat_Body", arm)
    return arm


def lighten(arm, most):
    """Fewer triangles where the surface is smooth, so a fully loaded person stays under the fleet's limit."""
    ob = next(o for o in arm.children if o.name.endswith("_Body"))
    n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if n > most:
        d = ob.modifiers.new("Lighten", "DECIMATE")
        d.ratio = most / n
        ob.modifiers.move(len(ob.modifiers) - 1, 0)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=d.name)


def ease_in(x):
    x = min(max(x, 0), 1)
    return x * x * (3 - 2 * x)


def landfall():
    """Field outfit: hip-length oilskin for Slackwater drizzle and other people's weather, hood rolled down, salvage harness, tall boots, knee pads."""
    s, arm = Skin(dress("Landfall", "mustard", "cream", "slate", "dark", "turquoise")), rig("Landfall")
    body(s, TORSO, 1.10, "long", .31, .98)
    layer(s, TORSO, .64, .86, .004, LEGS)
    layer(s, TORSO, .815, 1.122, .011, TOP)
    waist = next(r for r in smooth(TORSO, 12) if r[0] >= .80)
    skirt(s, (waist[0] + .03, waist[1] + .012, waist[2] + .014, waist[3]), .635, TOP, .022)
    hem = [(.666, .0185), (.646, .0208)]
    s.loops([[V(((waist[1] + .012 + g + e) * math.cos(t), waist[3] + (waist[2] + .014 + g * 1.05 + e) * math.sin(t), z)) for t in turn(44)] for (z, g), e in ((hem[0], -.003), (hem[0], .003), (hem[1], .003), (hem[1], -.003))],
            UNDER, ["hips", "thigh_L", "thigh_R"], cap=False)                                       # pale stripe that shows in the dark
    panel(s, TORSO, .84, 1.10, .16, TOP, ["spine", "chest"], .017, 12, 5)                              # storm flap
    cuffs(s, .288, .011, SHOE)                                                                       # turned-down boot tops
    ring(s, TORSO, .982, 1.004, .0135, UNDER, ["chest"])
    roll = []                                                                                       # hood rolled down round the neck, thick behind
    for k in turn(12):
        row = []
        for t in turn(32):
            back = .5 + .5 * math.sin(t)
            r = .010 + .013 * back
            row.append(V(((.072 + r * math.cos(k)) * math.cos(t), .008 + (.068 + .016 * back + r * math.cos(k)) * math.sin(t), 1.122 - .004 * back + r * 1.1 * math.sin(k))))
        roll.append(row)
    s.loops(roll + [roll[0]], TRIM, ["chest"], cap=False)
    ring(s, TORSO, .822, .852, .020, SHOE, ["hips", "spine"])                                         # harness
    for sx in (-1, 1):
        strap(s, TORSO, [(sx * .62, .845), (sx * .60, .95), (sx * .66, 1.05), (sx * .80, 1.098)], .075, .018, SHOE, ["spine", "chest"])
        strap(s, TORSO, [(math.pi - sx * .20, .845), (math.pi - sx * .40, .97), (math.pi - sx * .70, 1.08)], .075, .018, SHOE, ["spine", "chest"])
        s.part(lambda b, p=on(TORSO, .96, FRONT + sx * .60, .021): cbox(b, facing(p, (sx * .55, -1, 0)), (.030, .022, .008), METAL_, .003), ["chest"])
        s.blob((sx * .080, -.045, .372), (.040, .022, .050), SHOE, [f"thigh_{'L' if sx > 0 else 'R'}", f"shin_{'L' if sx > 0 else 'R'}"])
    p = on(TORSO, .837, FRONT, .026)
    s.part(lambda b: lathe(b, facing(p, (0, -1, 0)), [(-.004, .020), (.004, .020), (.004, .012), (-.004, .012), (-.004, .020)], [METAL_], 18), ["hips"])
    d, o = V((ARM.x, 0, ARM.z)), V((SHOULDER.x, 0, SHOULDER.z))
    s.tube(o, d, [(.108, .040, .038), (.110, .0515, .0485), (.150, .0510, .0480), (.152, .040, .038)], JOB, ["upper_arm_L"], sides=22, per=1)     # job shown as an arm band
    s.build("Landfall_Body", arm)
    return arm


def pack():
    """Salvage pack: patched canvas, bedroll under the lid strap, lamp on the left strap."""
    s, arm = Skin([material("Pack canvas", CLOTH["kelp"], 0, .85), material("Pack straps", CLOTH["dark"], 0, .7), material("Pack patch", CLOTH["coral"], 0, .8), material("Pack bedroll", CLOTH["cream"], 0, .9),
                   material("Pack metal", CLOTH["steel"], .85, .4), material("Pack lamp light", (1, .85, .6), 0, .4, 3)]), rig("Pack")
    F = facing((0, .165, .960), (0, 1, 0))
    s.part(lambda b: (cbox(b, F, (.225, .235, .120), 0, .030), cbox(b, F @ T(0, .082, .012), (.232, .085, .118), 0, .026), cbox(b, F @ T(-.045, -.055, .064), (.085, .080, .030), 0, .010), cbox(b, F @ T(.055, -.055, .061), (.080, .062, .008), 2, .003),
                      cbox(b, F @ T(-.06, .02, .010), (.018, .240, .124), 1, .004), cbox(b, F @ T(.06, .02, .010), (.018, .240, .124), 1, .004)), ["chest"])
    s.part(lambda b: lathe(b, basis((-.145, .178, .815), (0, 1, 0), (0, 0, 1), (1, 0, 0)), [(0, .020), (.004, .036), (.286, .036), (.290, .020)], [3], 18), ["chest"])
    for x in (-.075, .075):
        s.part(lambda b: lathe(b, basis((x - .009, .178, .815), (0, 1, 0), (0, 0, 1), (1, 0, 0)), [(0, .034), (0, .0385), (.018, .0385), (.018, .034), (0, .034)], [1], 18), ["chest"])
    for sx in (-1, 1):
        strap(s, TORSO, [(sx * 1.45, .885), (sx * 1.02, .93), (sx * .84, 1.0), (sx * .86, 1.07), (sx * 1.15, 1.103), (sx * 2.0, 1.103), (sx * 2.55, 1.06)], .11, .026, 1, ["chest"], 30)
        strap(s, TORSO, [(sx * 1.45, .885), (sx * 2.1, .875), (sx * 2.5, .88)], .07, .026, 1, ["chest"], 8)
    L = facing(on(TORSO, 1.035, FRONT + .84, .036), (.45, -1, .05))
    s.part(lambda b: (cbox(b, L, (.036, .056, .024), 4, .006), lathe(b, L @ T(0, .008, .010), [(0, .017), (.012, .019), (.014, .015)], [4, 4], 16), lathe(b, L @ T(0, .008, .023), [(0, .0145), (.004, .012)], [5], 16)), ["chest"])
    s.build("Pack_Body", arm)
    return arm


def pouches():
    s, arm = Skin([material("Pouch belt", CLOTH["dark"], 0, .7), material("Pouch canvas", CLOTH["mustard"], 0, .85), material("Pouch buckle", CLOTH["steel"], .85, .4)]), rig("Pouches")
    ring(s, TORSO, .800, .828, .024, 0, ["hips"])
    for a, w in ((-1.30, .080), (-2.10, .062), (1.95, .090)):
        p = on(TORSO, .800, FRONT + a, .040)
        n = V((math.cos(FRONT + a), math.sin(FRONT + a), 0))
        F = facing(p, n)
        s.part(lambda b: (cbox(b, F @ T(0, -.012, 0), (w, .085, .038), 1, .010), cbox(b, F @ T(0, .020, .005), (w + .006, .034, .040), 1, .008), cbox(b, F @ T(0, .004, .026), (.014, .020, .006), 2, .002)), ["hips"])
    s.part(lambda b, p=on(TORSO, .814, FRONT, .028): cbox(b, facing(p, (0, -1, 0)), (.040, .034, .008), 2, .003), ["hips"])
    s.build("Pouches_Body", arm)
    return arm


def toolroll():
    """Spanners and a pry bar strapped to the right thigh."""
    s, arm = Skin([material("Tool canvas", CLOTH["coral"], 0, .85), material("Tool straps", CLOTH["dark"], 0, .7), material("Tool steel", CLOTH["steel"], .85, .4), material("Tool grips", CLOTH["mustard"], 0, .6)]), rig("ToolRoll")
    F = facing((-.150, .000, .480), (-1, 0, .10))
    s.part(lambda b: (cbox(b, F, (.092, .120, .022), 0, .008), cbox(b, F @ T(0, -.030, .008), (.096, .060, .020), 0, .006),
                      bar(b, F @ V((-.026, .02, .006)), F @ V((-.026, .092, .006)), .012, 3), bar(b, F @ V((0, .02, .006)), F @ V((0, .084, .006)), .010, 2), cbox(b, F @ T(0, .088, .006), (.024, .018, .010), 2, .003),
                      bar(b, F @ V((.026, .02, .006)), F @ V((.026, .078, .006)), .013, 3)), ["thigh_R"])
    for z, r in ((.512, 0), (.448, -.001)):
        s.loops([[V((-.080 + (.0625 + r + g) * math.cos(t), -.002 + (.0690 + r + g) * math.sin(t), h)) for t in turn(24)] for h, g in ((z, -.003), (z, .003), (z + .016, .003), (z + .016, -.003))], 1, ["thigh_R"], cap=False)
    s.build("ToolRoll_Body", arm)
    return arm


def hat():
    s, arm = Skin([material("Hat straw", (.52, .47, .36), 0, .9), material("Hat band", CLOTH["turquoise"], 0, .8)]), rig("Hat")
    wide_hat(s, 0, 1)
    s.build("Hat_Body", arm)
    return arm


def cap():
    """Knitted cap with a turned-up edge and a bobble, roomy enough for the widest and the tallest head; it stops above the ears."""
    s, arm = Skin([material("Cap knit", CLOTH["coral"], 0, .95), material("Cap edge", CLOTH["cream"], 0, .95)]), rig("Cap")
    P = face_species.SPECIES["pellin"]["head"]
    H = .1025
    for mat, thick, keep in ((0, .0145, None), (1, .0215, 7)):
        h = Head(width=.102, height=H, depth=.103, jaw=.95, square=2.7, neck=.046, ears=P["ears"], hair=dict(front=41, temple=36, side=24, nape=-14, thick=thick))
        v, f = h.hair_part()
        rows = v.reshape(-1, 72, 3)[:, ::2]
        if keep:
            rows = np.concatenate([rows[:keep], rows[keep - 1:keep] * .955])
        s.loops([[V((x * GROWN, y * GROWN - .006, CHIN + H * GROWN + z * GROWN)) for x, y, z in r] for r in (rows if keep else rows[5:-1])], mat, ["head"], cap=not keep)
    s.blob((0, .004, CHIN + 2 * H * GROWN + .030), (.026, .026, .025), 1, ["head"], u=14, v=8)
    s.build("Cap_Body", arm)
    return arm


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    start(2)
    for f in (dungarees, waistcoat, landfall, pack, pouches, toolroll, hat, cap):
        if not only or f.__name__ in only:
            arm = f()
            lighten(arm, dict(landfall=13600).get(f.__name__, 15000))
            export(os.path.join("people-kit", "parts", f.__name__), arm)
            tally(f.__name__, arm)
    if not only or "gardener" in only:
        arm = townsperson("Gardener", hat=False)
        lighten(arm, 15500)
        export(os.path.join("people-kit", "parts", "gardener"), arm)
        tally("gardener", arm)
