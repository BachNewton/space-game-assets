"""Builds the Ombrey's three hand tools, each its own .glb with its origin at the main grip, -Y forward and Z up.

  surety_cane      walking cane whose octagonal shaft opens into a stun fork
  long_guarantor   long-barreled emitter with a folding stock and a swappable power cell
  assay_glass      assayer's instrument: sample tray, lens turret and brass scale ring

Run through the fleet queue:  run_blender.py build_equipment.py [--draft] [--only 19_equipment,20_equipment_held]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_ship import *  # noqa: E402,F403
from mathutils.bvhtree import BVHTree  # noqa: E402
import ombrey  # noqa: E402

PICK = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else ("19_equipment", "20_equipment_held")
A = R(90, "X")                                       # lathe axis onto -Y
LIFT = .024                                          # thumb room between a grip and the body above it
FOLD = 170                                           # degrees the stock turns between folded and open


def bands(bm, M, r, zs, seg=16, w=.0014, h=.0022):
    for z in zs:
        lathe(bm, [(r - .001, z - h), (r + w, z - h / 2), (r + w, z + h / 2), (r - .001, z + h)], BRASS, seg, M, closed=True)


def cane():
    """0.86 m from grip to ferrule. The lower shaft is a sleeve that draws back while two tines swing apart."""
    r = empty("SuretyCane", None, .1)
    bm = bmesh.new()
    lathe(bm, [(.0135, -.058), (.0170, -.052), (.0178, -.030), (.0168, 0), (.0178, .030), (.0170, .052), (.0135, .058)],
          [BRASS, SHADE, SHADE, SHADE, SHADE, BRASS], 16)                        # crossbar the hand closes on
    bands(bm, I, .0172, [-.034 + .0136 * i for i in range(6)])
    for s in (-1, 1):
        lathe(bm, [(.0135, .058), (.0205, .062), (.0205, .070), (.0150, .078), (.0060, .081)], BRASS, 16, I if s > 0 else R(180, "X"))
    lathe(bm, [(.0110, .010), (.0150, .024), (.0150, .040), (.0128, .050)], BRASS, 8, A)
    lathe(bm, [(.0118, .046), (.0118, .440)], BURG, 8, A)                        # upper shaft
    bands(bm, A, .0120, (.070, .250, .425), 16, .0022, .007)
    for k in range(8):
        beam(bm, A @ corner_rot(k), (0, .0122, .080), (0, .0122, .240), .0016, BRASS)
    box(bm, A, (0, .0125, .100), (.006, .003, .018), GOLD)                       # charge light
    lathe(bm, [(.0060, .436), (.0060, .640)], STEEL, 12, A)                      # core rod
    lathe(bm, [(.0080, .624), (.0100, .630), (.0100, .650), (.0070, .656)], [STEEL, BRASS, STEEL], 12, A)
    box(bm, I, (0, -.6685, 0), (.0190, .0086, .0225), BRASS)                     # fork hinge: a block on the shaft with a cheek above and below the tines
    for s in (-1, 1):
        box(bm, I, (0, -.6730, s * .0140), (.0205, .0176, .0032), BRASS)
        for x in (-.004, .004):                      # pin heads
            lathe(bm, [(.0024, 0), (.0024, .0012)], STEEL, 10, T(x, -.6765, s * .0156) @ (I if s > 0 else R(180, "X")))
    finish(bm, "SuretyCane_Shaft", r)
    bm = bmesh.new()
    lathe(bm, [(.0150, .442), (.0150, .452), (.0132, .456), (.0132, .660), (.0118, .664), (.0104, .664), (.0104, .442)],
          [BRASS, BRASS, BURG, BRASS, SHADE, SHADE, SHADE], 8, A, closed=True)
    for k in range(0, 8, 2):
        beam(bm, A @ corner_rot(k), (0, .0138, .470), (0, .0138, .640), .0014, BRASS)
    sleeve = finish(bm, "SuretyCane_Sleeve", r, (0, -.442, 0))
    tines = []
    for s in (-1, 1):                                # two half-shafts, flat faces lined with the stun contacts
        bm = bmesh.new()
        half = [(s * .0008, -.0118), (s * .0050, -.0118), (s * .0118, -.0050), (s * .0118, .0050), (s * .0050, .0118), (s * .0008, .0118)]
        loft_y(bm, [(-.6735, half), (-.835, half), (-.852, [(x * .62, z * .62) for x, z in half])], [CREAM, BRASS], None, STEEL)
        for j in range(6):
            box(bm, I, (s * .0010, -.690 - j * .024, 0), (.0024, .010, .012), GOLD)
        lathe(bm, [(.0026, -.0124), (.0026, .0124)], BRASS, 12, T(s * .004, -.6765, 0))
        tines.append((finish(bm, f"SuretyCane_Tine_{'L' if s > 0 else 'R'}", r, (s * .004, -.6765, 0)), s))
    empty("Grip_Main", r, .04)
    empty("Grip_Off", r, .04, (0, -.16, 0)).rotation_euler = (math.radians(90), 0, 0)      # along the shaft
    empty("Holster", r, .04, (0, -.25, 0))
    empty("Tip", r, .04, (0, -.855, 0), forward=(0, -1, 0))
    hull("Collision_SuretyCane", r, corners(-.014, .014, -.855, .014, -.014, .014))
    hull("Collision_SuretyCane_Handle", r, corners(-.02, .02, -.02, .02, -.08, .08))
    move_clip("Fork_Deploy", sleeve, [(1, (0, 0, 0), None), (12, (0, .150, 0), None)])
    for ob, s in tines:
        move_clip("Fork_Deploy", ob, [(1, None, 0), (10, None, 0), (20, None, s * 13)])
    return r


def rifle():
    """1.08 m with its stock open. Octagonal barrel, lacquered fore-end, cell loaded from below ahead of the guard."""
    r = empty("LongGuarantor", None, .1)
    bm = bmesh.new()
    U = T(0, 0, LIFT)
    G = R(-14, "X")                                  # raked pistol grip through the origin

    def oval(w, d, z):
        return [G @ Vector((w * math.cos(math.pi * k / 8), d * math.sin(math.pi * k / 8), z)) for k in range(16)]

    def body(w, h, c, z0=.074):
        return [(x, z + z0) for x, z in chamfered(w, h, c)]
    loft_y(bm, [(.095, body(.017, .020, .006)), (.085, body(.021, .026, .008)), (-.060, body(.022, .028, .008)), (-.170, body(.022, .028, .008)), (-.185, body(.0175, .022, .007))],
           [BRASS, BURG, BURG, BRASS], None, STEEL)
    for y in (.060, -.030, -.150):                   # receiver bands and side plates
        loft_y(bm, [(y + .004, body(.0232, .0292, .0085)), (y - .004, body(.0232, .0292, .0085))], BRASS, None, BRASS)
    for s in (-1, 1):
        box(bm, I, (s * .0222, .012, .078), (.002, .070, .026), CREAM)
        box(bm, I, (s * .0222, -.090, .078), (.002, .096, .026), CREAM)
        box(bm, I, (s * .0234, -.090, .078), (.001, .070, .006), GOLD)
        lathe(bm, [(.006, .0225), (.006, .0255), (.004, .0265)], BRASS, 12, T(0, .035, .062) @ R(90 * s, "Y"))
    loft_y(bm, [(-.184, body(.017, .018, .006, .07)), (-.200, body(.0215, .0225, .008, .07)), (-.330, body(.0205, .0215, .008, .07)), (-.400, body(.0190, .020, .007, .07)),
                (-.412, body(.0165, .017, .006, .07))], [BRASS, SHADE, SHADE, BRASS], None, STEEL)
    for i in range(8):
        loft_y(bm, [(y - i * .021, body(.0218, .0226, .008, .07)) for y in (-.222, -.227)], BRASS if i in (0, 7) else SHADE, None, SHADE)
    B = T(0, 0, .076) @ A                            # barrel: long octagon with emitter rings
    lathe(bm, [(.0118, .400), (.0108, .600), (.0108, .612)], [CREAM, STEEL], 8, B)
    bands(bm, B, .0112, (.425, .500, .575), 16, .0035, .006)
    lathe(bm, [(.0130, .606), (.0175, .614), (.0175, .652), (.0150, .660), (.0095, .660), (.0095, .628)], [BRASS, BURG, BRASS, BRASS, SHADE], 8, B)
    lathe(bm, [(.0070, .620), (.0060, .650), (.0025, .656)], GOLD, 12, B)
    guard = [(-.075, .047), (-.083, .018), (-.068, .004), (-.034, .000)]
    for (y0, z0), (y1, z1) in zip(guard, guard[1:]):
        beam(bm, I, (0, y0, z0), (0, y1, z1), .006, BRASS)
    beam(bm, I, (0, -.046, .046), (0, -.042, .020), .005, STEEL)                 # trigger
    S = T(0, -.030, .124) @ A                        # sight
    lathe(bm, [(.0110, -.050), (.0125, -.046), (.0125, .046), (.0140, .052), (.0140, .062), (.0110, .064)], [BRASS, SHADE, SHADE, BRASS, BRASS], 16, S)
    lathe(bm, [(.0100, .0635), (.0100, .0655)], GOLD, 16, S)
    for y in (-.005, -.060):
        box(bm, I, (0, y, .108), (.012, .014, .016), STEEL)
    for y in (-.145, -.090):                         # cell well
        box(bm, I, (0, y, .044), (.044, .006, .010), BRASS)
    box(bm, I, (0, .094, .074), (.016, .014, .040), STEEL)                       # stock hinge block
    lathe(bm, [(.0055, .048), (.0055, .100)], BRASS, 12, T(.026, .098, 0))
    for z in (.052, .098):
        box(bm, I, (.013, .098, z), (.026, .010, .006), STEEL)
    bmesh.ops.transform(bm, matrix=U, verts=bm.verts)
    skin(bm, [oval(*q) for q in ((.0150, .0215, -.066), (.0168, .0235, -.060), (.0160, .0215, -.030), (.0150, .0200, .005), (.0158, .0220, .034), (.0165, .0260, .052 + LIFT))],
         [BRASS, SHADE, SHADE, SHADE, SHADE], BRASS)
    for i in range(5):
        for s in (-1, 1):
            box(bm, G, (s * .0158, 0, -.045 + i * .017), (.0022, .026, .0025), BRASS)
    finish(bm, "LongGuarantor_Body", r)
    bm = bmesh.new()                                 # power cell
    M = T(0, -.1175, LIFT)
    lathe(bm, [(.0185, -.052), (.0215, -.046), (.0215, -.034), (.0195, -.030), (.0195, .026), (.0175, .044)], [BRASS, BRASS, CREAM, BURG, STEEL], 8, M)
    for k in range(8):
        box(bm, M @ face_rot(k), (0, .0195, -.004), (.007, .0016, .040), GOLD)
    lathe(bm, [(.008, -.056), (.008, -.051)], BRASS, 12, M)
    cell = finish(bm, "LongGuarantor_Cell", r, (0, -.1175, 0))
    bm = bmesh.new()                                 # stock, stored folded forward along the left side
    H = U @ T(.026, .098, 0) @ R(FOLD, "Z") @ T(-.026, -.098, 0)
    for z in (.060, .090):
        beam(bm, H, (.026, .102, z), (.010, .300, z - (.030 if z < .07 else 0)), .009, STEEL)
        lathe(bm, [(.0085, -.0045), (.0085, .0045)], BRASS, 12, U @ T(.026, .098, z))
    pad = [(-.013, .300), (.013, .300), (.013, .322), (-.013, .322)]
    skin(bm, [[H @ Vector((x * k + .006, y, z)) for x, y in pad] for z, k in ((-.020, .7), (-.010, 1), (.095, 1), (.108, .7))], [BRASS, BURG, BRASS], BRASS)
    box(bm, H, (.006, .326, .042), (.022, .010, .110), SHADE)
    box(bm, H, (.017, .200, .076), (.012, .110, .028), BURG)
    stock = finish(bm, "LongGuarantor_Stock", r, (.026, .098, .075 + LIFT))
    empty("Grip_Main", r, .04)
    empty("Grip_Off", r, .04, (0, -.240, .066 + LIFT)).rotation_euler = Matrix(((0, 1, 0), (0, 0, -1), (-1, 0, 0))).to_euler()      # palm up under the fore-end, thumb forward
    empty("Butt", r, .04, (.006, .331, .072), forward=(0, 1, 0))                 # sits against the shoulder with the stock open
    empty("Holster", r, .04, (0, .02, .104 + LIFT))
    empty("Muzzle_01", r, .04, (0, -.662, .076 + LIFT), forward=(0, -1, 0))
    empty("Sight", r, .04, (0, .03, .124 + LIFT), forward=(0, -1, 0))
    hull("Collision_LongGuarantor", r, corners(-.024, .024, -.41, .10, .044 + LIFT, .138 + LIFT))
    hull("Collision_LongGuarantor_Barrel", r, corners(-.018, .018, -.662, -.40, .058 + LIFT, .094 + LIFT))
    hull("Collision_LongGuarantor_Grip", r, corners(-.018, .018, -.14, .03, -.066, .05 + LIFT))
    hull("Collision_LongGuarantor_Stock", stock, corners(-.040, -.005, 0, .232, -.095, .033, R(FOLD, "Z")))
    move_clip("Stock_Unfold", stock, [(1, None, 0), (5, None, 0), (24, None, -FOLD)])
    move_clip("Cell_Swap", cell, [(1, (0, 0, 0), None), (12, (0, 0, -.11), None), (22, (0, 0, -.11), None), (34, (0, 0, 0), None)])
    return r


def assay():
    """Palm instrument: handle below, octagonal case, lens turret ahead, scale ring round the turret, tray in the base."""
    r = empty("AssayGlass", None, .1)
    bm = bmesh.new()
    lathe(bm, [(.0130, -.066), (.0165, -.060), (.0172, -.030), (.0158, 0), (.0165, .036), (.0190, .044 + LIFT)], [BRASS, SHADE, SHADE, SHADE, BRASS], 16)
    bands(bm, I, .0164, [-.038 + .015 * i for i in range(5)])
    C = T(0, -.018, LIFT)
    lathe(bm, [(.040, .042), (.050, .050), (.052, .056), (.052, .064)], [BRASS, BURG, BRASS], 8, C)        # base under the tray slot
    lathe(bm, [(.052, .084), (.052, .108), (.046, .118), (.030, .121)], [BURG, BURG, CREAM], 8, C)
    for x in (-1, 1):
        box(bm, C, (x * .044, .006, .074), (.012, .062, .022), BURG)
    box(bm, C, (0, .042, .074), (.080, .010, .022), BURG)
    box(bm, C, (0, .0535, .098), (.036, .003, .019), GOLD)                       # readout facing the holder
    for x in (-.0195, .0195):
        box(bm, C, (x, .054, .098), (.003, .004, .023), BRASS)
    for z in (.0865, .1095):
        box(bm, C, (0, .054, z), (.042, .004, .003), BRASS)
    for i in range(3):
        lathe(bm, [(.0042, .1195), (.0042, .1245), (.0030, .1255)], [BRASS, CREAM], 12, C @ T(-.018 + i * .018, .022, 0))
    for k in range(8):
        beam(bm, C @ corner_rot(k), (0, .0563, .086), (0, .0563, .107), .003, BRASS)
    S = T(0, -.074, .098 + LIFT) @ A                        # fixed barrel the turret turns on
    lathe(bm, [(.0200, -.010), (.0200, .012), (.0160, .016)], [STEEL, BRASS], 24, S)
    finish(bm, "AssayGlass_Case", r)
    bm = bmesh.new()                                 # scale ring with graduation marks
    lathe(bm, [(.0205, -.002), (.0310, -.002), (.0330, .001), (.0330, .007), (.0300, .010), (.0205, .010)], BRASS, 32, S, closed=True)
    for j in range(32):
        mark = .0065 if j % 4 == 0 else .0035
        box(bm, S @ R(11.25 * j, "Z"), (0, .0290 - mark / 2, .0102), (.0009, mark, .0010), SHADE)
    ring = finish(bm, "AssayGlass_ScaleRing", r, S.translation)
    bm = bmesh.new()                                 # turret: three lenses
    lathe(bm, [(.0190, .012), (.0265, .016), (.0265, .024), (.0230, .029)], [STEEL, BURG, BRASS], 24, S)
    for j, (rad, reach) in enumerate(((.0100, .058), (.0078, .044), (.0078, .050))):
        N = S @ R(120 * j, "Z") @ T(0, .0125, 0)
        lathe(bm, [(rad, .026), (rad, reach - .006), (rad + .0012, reach - .005), (rad + .0012, reach), (rad - .002, reach), (rad - .002, reach - .008)],
              [CREAM if j == 0 else STEEL, BRASS, BRASS, BRASS, SHADE], 16, N)
        lathe(bm, [(rad - .0022, reach - .008), (rad - .0040, reach - .003)], GOLD if j == 0 else SHADE, 16, N)
    turret = finish(bm, "AssayGlass_LensTurret", r, S.translation)
    bm = bmesh.new()                                 # sample tray with three wells
    box(bm, C, (0, -.006, .0700), (.072, .080, .006), CREAM)
    box(bm, C, (0, -.0475, .0740), (.076, .004, .018), BURG)
    box(bm, C, (0, -.0505, .0740), (.030, .004, .005), BRASS)
    for x in (-.023, 0, .023):
        lathe(bm, [(.0078, .072), (.0098, .072), (.0098, .076), (.0078, .076)], BRASS, 20, C @ T(x, -.026, 0), closed=True)
        lathe(bm, [(.0055, .073), (.0045, .0785), (.0015, .080)], GOLD if x == 0 else SHADE, 8, C @ T(x, -.026, 0))
    tray = finish(bm, "AssayGlass_SampleTray", r, (0, -.018, .074 + LIFT))
    empty("Grip_Main", r, .04)
    empty("Grip_Off", r, .04, (.05, -.018, .09 + LIFT))
    empty("Holster", r, .04, (0, .035, .09 + LIFT))
    empty("Sensor", r, .04, (0, -.134, .1105 + LIFT), forward=(0, -1, 0))
    hull("Collision_AssayGlass", r, corners(-.056, .056, -.075, .04, .042 + LIFT, .122 + LIFT))
    hull("Collision_AssayGlass_Turret", r, corners(-.034, .034, -.134, -.075, .064 + LIFT, .132 + LIFT))
    hull("Collision_AssayGlass_Handle", r, corners(-.018, .018, -.018, .018, -.066, .042 + LIFT))
    move_clip("Assay_Run", tray, [(1, (0, 0, 0), None), (15, (0, -.046, 0), None), (40, (0, -.046, 0), None), (56, (0, 0, 0), None)])
    move_clip("Assay_Run", ring, [(1, None, 0), (56, None, 0), (80, None, 225), (90, None, 225)], axis=1)
    move_clip("Assay_Run", turret, [(1, None, 0), (56, None, 0), (72, None, 120), (90, None, 120)], axis=1)
    return r


MAKERS = {"surety_cane": cane, "long_guarantor": rifle, "assay_glass": assay}


def build_tools():
    """Builds and writes each tool alone, because every file uses the same marker names, then prefixes the names."""
    tools = {}
    for key, make in MAKERS.items():
        r = make()
        group = [r, *r.children_recursive]
        unwrap(group)
        bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 90
        export(f"{key}.glb", group)
        pts = [o.matrix_world @ v.co for o in solids(group) for v in o.data.vertices]
        print("BUILD OK", key, "triangles", count(group), "size", [round(max(p[i] for p in pts) - min(p[i] for p in pts), 3) for i in range(3)])
        for ob in group:
            ob.name = f"{key}:{ob.name}"
        tools[key] = group
    return tools


def main():
    setup()
    tools = build_tools()
    roots = {k: g[0] for k, g in tools.items()}

    # ---- presentation scene, not exported
    import build_character
    cam = ombrey.studio(DRAFT)
    roots["surety_cane"].matrix_world = T(-.42, .05, 1.34) @ R(90, "Z") @ R(62, "Y")
    roots["long_guarantor"].matrix_world = T(-.12, .05, 1.10) @ R(90, "Z")
    roots["assay_glass"].matrix_world = T(.10, -.35, .93) @ R(-35, "Z")
    keep = {k: r.matrix_world.copy() for k, r in roots.items()}
    for key, clip in (("surety_cane", dict(Fork_Deploy=20)), ("long_guarantor", dict(Stock_Unfold=24)), ("assay_glass", dict(Assay_Run=25))):
        pose(tools[key], **clip)
    if "19_equipment" in PICK:
        ombrey.shoot(cam, os.path.join(HERE, "renders", "19_equipment.png"), (0, -2.2, 1.40), (0, 0, 1.095), 57, (1600, 900))
    pose(tools["surety_cane"])
    pose(tools["assay_glass"])
    X, Y, Z = ombrey.X, ombrey.Y, ombrey.Z
    held = []
    for x, key, extra in (
            (-1.0, "surety_cane", {"upper_arm_R": [(Y, -24)], "forearm_R": []}),
            (0, "long_guarantor", {}),
            (1.0, "assay_glass", {"upper_arm_R": [(Y, -22), (X, -30)], "forearm_R": [(X, -70), (Z, 12)], "head": [(X, 14), (Z, -8)]})):
        arm, pieces, socks, clips = build_character.make()
        arm.location.x = x
        turns = {**ombrey.stand(), "fingers_R": ombrey.FIST_R, **extra}
        if key == "long_guarantor":                  # shouldered: butt in the hollow of the shoulder, chest turned so the off hand reaches the fore-end
            turns.update({"chest": [(Z, -24)], "head": [(Z, 14), (X, 5)]})
            v_ = [0] * 8
            right = lambda v: v_.__setitem__(slice(None), v) or {**turns, "upper_arm_R": [(Y, v[0]), (X, v[1]), (Z, v[2])], "forearm_R": [(X, v[3]), (Z, v[4])], "hand_R": [(ombrey.ROLL_R, v[5]), (X, v[6]), (Z, v[7])]}
            aim = Vector((.30, -.95, -.05)).normalized()
            ombrey.set_pose(arm, turns)
            bpy.context.view_layer.update()
            hollow = arm.pose.bones["upper_arm_R"].head + Matrix.Rotation(math.radians(-24), 3, "Z") @ Vector((.022, -.098, -.040))

            def miss():
                m = socks[0].matrix_world
                p, fwd, up = m.translation - arm.location, -m.col[1].to_3d(), m.col[2].to_3d()
                elbow = arm.pose.bones["forearm_R"].head
                butt = m @ Vector((.006, .331, .072)) - arm.location
                return (butt - hollow).length * 14 + (1 - fwd.dot(aim)) * 5 + (1 - up.z) * 5 + max(elbow.z - 1.40, 0) * 4 + max(elbow.x + .20, 0) * 3 + max(abs(v_[6]) - 35, 0) * .03 + max(abs(v_[7]) - 30, 0) * .03
            best, err = ombrey.solve(arm, right, (-35, -35, 0, -95, 15, 0, 0, 0), miss, 220)
            m = socks[0].matrix_world
            print("CHECK rifle hold: butt", round(((m @ Vector((.006, .331, .072)) - arm.location) - hollow).length * 100, 1), "cm from the hollow of the shoulder, tilt",
                  round(math.degrees(math.acos(min(m.col[2].to_3d().z, 1))), 1), "deg, aim off by", round(math.degrees((-m.col[1].to_3d()).angle(aim)), 1), "deg")
            turns = right(best)
            bpy.context.view_layer.update()
            roots[key].matrix_world = socks[0].matrix_world.copy()
            bpy.context.view_layer.update()
            off = next(o for o in tools[key] if "Grip_Off" in o.name).matrix_world.copy()
            left = lambda v: {**turns, "upper_arm_L": [(Y, v[0]), (X, v[1]), (Z, v[2])], "forearm_L": [(X, v[3]), (Z, v[4])], "hand_L": [(ombrey.ROLL_L, v[5]), (X, v[6]), (Z, v[7])], "fingers_L": [(Y, 74)], "fingertip_L": [(Y, 58)]}

            def miss():
                m = socks[1].matrix_world
                elbow = arm.pose.bones["forearm_L"].head
                return ((m.translation - off.translation).length * 14 + (1 + m.col[0].z) * .8 + (1 - m.col[2].to_3d().dot(aim)) * 2 +         # palm up under the fore-end, thumb side forward
                        max(.10 - elbow.x, 0) * 4 + max(elbow.z - 1.25, 0) * 3 + max(best_v() - 45, 0) * .03)
            best_v = lambda: math.degrees(arm.pose.bones["hand_L"].rotation_quaternion.angle)
            best, err2 = ombrey.solve(arm, left, (10, -40, 0, -50, -30, 0, 0, 0), miss, 260)
            turns = left(best)
            print("CHECK rifle hold: off hand", round((socks[1].matrix_world.translation - off.translation).length * 100, 1), "cm from its grip, thumb side off the barrel by", round(math.degrees(socks[1].matrix_world.col[2].to_3d().angle(aim))), "deg, palm up", round(-socks[1].matrix_world.col[0].z, 2), "wrist", round(best_v()))
        ombrey.set_pose(arm, turns)
        bpy.context.view_layer.update()
        roots[key].matrix_world = socks[0].matrix_world.copy()
        bpy.context.view_layer.update()
        held.append((arm, socks[0]))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for (arm, _), key in zip(held, MAKERS):          # do the body and the tool pass through each other?
        body = next(o for o in arm.children if o.type == "MESH").evaluated_get(dg)
        me = body.to_mesh()
        tr = BVHTree.FromPolygons([body.matrix_world @ v.co for v in me.vertices], [p.vertices[:] for p in me.polygons])
        hits = {ob.name: n for ob in solids(tools[key]) if (n := len(tree(ob).overlap(tr)))}
        low = min((ob.matrix_world @ v.co).z for ob in solids(tools[key]) for v in ob.data.vertices)
        print("CHECK held", key, "faces crossing the body:", hits or "none", "lowest point", round(low, 3))
        body.to_mesh_clear()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "equipment.blend"))
    if "20_equipment_held" in PICK:
        ombrey.shoot(cam, os.path.join(HERE, "renders", "20_equipment_held.png"), (-.9, -5.4, 1.5), (0, 0, .97), 50, (1600, 900))
    for (_, sock), name in zip(held, ("draft_grip_cane", "draft_grip_rifle", "draft_grip_assay")):
        if name in PICK:
            p = sock.matrix_world.translation
            ombrey.shoot(cam, os.path.join(HERE, "renders", name + ".png"), p + Vector((-.35, -.65, .22)), p, 50, (900, 900))
    if "draft_rifle_side" in PICK:
        for i, (x, y) in enumerate(((-1.6, -.7), (.5, -2.0))):
            ombrey.shoot(cam, os.path.join(HERE, "renders", f"draft_rifle_side{i}.png"), (x, y, 1.6), (0, -.2, 1.3), 50, (900, 900))


if __name__ == "__main__":
    main()
