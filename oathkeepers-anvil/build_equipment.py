"""Builds three hand-held props for the Brannoc crew of Oathkeeper's Anvil.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_equipment.py
      optional, after `--`: --only 19_equipment, --out DIR, --draft

  threshold.glb      breaching maul: square face, wedge face, counterweight that slides into the blow   clip Weight_Slide
  long_answer.glb    shoulder-braced slug thrower with a drum of thick cartridges and a front shield     clip Drum_Cycle
  plain_hearing.glb  hull tester: clamp foot, striker and round dial                                     clip Strike_Test
Origin at the main grip, -Y forward, +Z up, metres. Line up Grip_Main with the wearer's Hand_R and Grip_Off with Hand_L.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brannoc import *  # noqa: E402,F403
import build_character as people  # noqa: E402

ONLY, OUT = options(sys.argv)
scene = people.scene                                                           # the crew script has already opened an empty scene
F, UP = -Y, Z                                                                  # forward and up on every tool
tools = {}


def along(y0=0.0, x=0.0, z=0.0):
    """Frame whose outward axis runs forward (-Y) from the given point."""
    return frame((x, y0, z), F, Z)


def mark(top, name, loc, fwd=(0, -1, 0), up=(0, 0, 1)):
    """Empty with -Y along fwd and +Z along up."""
    ob = empty(name, .06, top, loc)
    f, u = Vector(fwd).normalized(), Vector(up)
    u = (u - f * u.dot(f)).normalized()
    ob.rotation_euler = Matrix(((-f).cross(u), -f, u)).transposed().to_euler()
    return ob


def grip_mark(top, name, loc, knuckles, thumb):
    """The hand that holds here: -Y out past the knuckles, +Z toward the thumb."""
    return mark(top, name, loc, knuckles, thumb)


CREW_HAND = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0))).to_4x4()                 # from there to the crew script's hands, whose -Y is the thumb and +Z the back of the hand


def grip(bm, a, b, r=.0185):
    """Wrapped handle between two points."""
    a, b = Vector(a), Vector(b)
    d = b - a
    fr = frame(a, d, X if abs(d.normalized().x) < .8 else Z)
    n = max(4, int(d.length / .016))
    prof = [(r * .85, 0)]
    for i in range(n):
        t0, t1 = d.length * (i + .12) / n, d.length * (i + .88) / n
        prof += [(r * 1.06, t0), (r * 1.06, t1), (r * .94, d.length * (i + 1) / n)]
    turned(bm, fr, prof, OX, 14, smooth=False)


def bolts(bm, fr, pts, r=.006, h=.005, mat=BRASS):
    for x, y in pts:
        turned(bm, fr @ Matrix.Translation((x, y, 0)), [(r, -.002), (r, h * .7), (r * .7, h)], mat, 8)


# ---------------------------------------------------------------- Threshold, the breaching maul
top = empty("Threshold", .2)
bm = bmesh.new()
lp = lambda w, h, y: [Vector((x * w, y, z * h)) for x, z in ((-1, -.5), (-.5, -1), (.5, -1), (1, -.5), (1, .5), (.5, 1), (-.5, 1), (-1, .5))]
skin(bm, [lp(.0165, .0205, y) for y in (.20, .16, -.52, -.62)], [ASH, SCORCH, ASH])         # haft
grip(bm, (0, .10, 0), (0, -.075, 0), .0215)
grip(bm, (0, -.20, 0), (0, -.345, 0), .0215)
turned(bm, along(.20), [(.020, -.045), (.030, -.040), (.030, .004), (.022, .010)], [BRASS, BRASS, ASH], 16)
skin(bm, [[Vector((0, .243, 0)) + Vector((.007 * math.cos(b), 0, 0)) + (Vector((0, math.cos(a), math.sin(a))) * (.020 + .007 * math.sin(b)))
           for b in [2 * math.pi * k / 8 for k in range(8)]] for a in [math.radians(-100 + 200 * i / 10) for i in range(11)]], ASH, smooth=True)      # wrist ring
Q = lambda x, y0, y1, z: [Vector((sx * x, y, z)) for sx, y in ((-1, y0), (1, y0), (1, y1), (-1, y1))]
skin(bm, [Q(.036, -.680, -.540, -.075), Q(.050, -.695, -.525, -.050), Q(.050, -.695, -.525, .050), Q(.036, -.680, -.540, .075)], [IRON, IRON, IRON])   # eye block
skin(bm, [Q(.040, -.672, -.548, .070), Q(.040, -.672, -.548, .098), Q(.056, -.690, -.530, .112), Q(.056, -.690, -.530, .158), Q(.049, -.683, -.537, .166)],
     [SCORCH, SCORCH, ASH, ASH], (SCORCH, ASH))                                             # square striking face
skin(bm, [Q(.040, -.672, -.548, -.070), Q(.040, -.676, -.544, -.098), Q(.006, -.700, -.520, -.205), Q(.002, -.702, -.518, -.212)], [SCORCH, IRON, ASH], (SCORCH, ASH))   # wedge
for s in (-1, 1):
    sd = frame((s * .050, -.61, 0), s * X, Z)
    plate(bm, sd, 0, 0, .110, .060, .008, OX, .004, base=-.005)
    plate(bm, sd, 0, 0, .056, .012, .011, CORE, .002, base=0)                              # strike-charge light
    bolts(bm, sd, [(q * .066, r * .036) for q in (-1, 1) for r in (-1, 1)], .007, .008)
    for q in (-1, 1):
        plate(bm, frame((s * .056, -.61, .135), s * X, Z), q * .045, 0, .022, .036, .004, IRON, .002, base=-.003)
turned(bm, along(-.695), [(.024, -.01), (.024, .010), (.016, .018)], BRASS, 16)
body = finish(bm, "ThresholdBody", top)
bm = bmesh.new()                                                               # counterweight, a heavy collar riding the haft
ring_ = lambda r, y: [Vector((r * math.cos(math.pi / 4 * (k + .5)) * 1.0, y, r * math.sin(math.pi / 4 * (k + .5)))) for k in range(8)]
skin(bm, [ring_(.036, .030), ring_(.047, .022), ring_(.047, -.022), ring_(.036, -.030)], [ASH, IRON, ASH])
turned(bm, along(.007), [(.0495, 0), (.0495, .014)], BRASS, 16)
weight = finish(bm, "ThresholdWeight", top)
weight.location = (0, -.395, 0)
key(weight, "location", ((1, (0, -.395, 0)), (5, (0, -.385, 0)), (11, (0, -.492, 0)), (14, (0, -.480, 0)), (19, (0, -.488, 0)), (31, (0, -.395, 0))))
to_track(weight, "Weight_Slide")
grip_mark(top, "Grip_Main", (0, 0, 0), UP, F)                                # knuckles on the side of the striking face
grip_mark(top, "Grip_Off", (0, -.272, 0), UP, F)
mark(top, "Tip", (0, -.61, .166), (0, 0, 1), (0, 1, 0))
mark(top, "Tip_Wedge", (0, -.61, -.212), (0, 0, -1), (0, 1, 0))
mark(top, "Holster", (0, -.42, 0))
helper_box("Collision_ThresholdHead", (-.056, .056), (-.70, -.52), (-.21, .166), top)
helper_box("Collision_ThresholdHaft", (-.03, .03), (-.52, .27), (-.03, .03), top)
tools["threshold"] = top

# ---------------------------------------------------------------- Long Answer, the slug thrower
top = empty("LongAnswer", .2)
AX = .105                                                                      # bore height over the grip
bm = bmesh.new()
sec = lambda w, z0, z1, c, y: [Vector(p) for p in ((-w + c, y, z0), (w - c, y, z0), (w, y, z0 + c), (w, y, z1 - c), (w - c, y, z1), (-w + c, y, z1), (-w, y, z1 - c), (-w, y, z0 + c))]
skin(bm, [sec(.040, .055, .150, .014, .130), sec(.052, .046, .162, .016, .110), sec(.052, .046, .162, .016, -.055), sec(.044, .060, .152, .014, -.075)], [SCORCH, IRON, SCORCH])     # receiver
skin(bm, [sec(.052, .058, .163, .016, -.205), sec(.056, .054, .167, .018, -.225), sec(.056, .054, .167, .018, -.285), sec(.040, .068, .150, .014, -.305)], [SCORCH, IRON, SCORCH])    # breech block ahead of the drum
for x in (-.042, .042):                                                        # frame rails over and beside the drum
    skin(bm, [[Vector((x + dx, y, .148 + dz)) for dx, dz in ((-.011, -.012), (.011, -.012), (.011, .012), (-.011, .012))] for y in (-.05, -.23)], ASH)
turned(bm, along(-.30, 0, AX), [(.036, 0), (.036, .19), (.045, .196), (.045, .262), (.040, .270), (.0235, .270), (.0235, .12)], [ASH, BRASS, SCORCH, SCORCH, BRASS, SOOT], 24, caps=(ASH, SOOT))
for q in (.03, .065, .10):                                                     # recoil sleeve bands
    turned(bm, along(-.30, 0, AX), [(.041, q), (.041, q + .016)], IRON, 24)
sh = frame((0, -.455, AX), F, Z)                                               # shield: four faceted plates round the barrel with a sight slot
for sx in (-1, 1):
    for (u0, u1, v0, v1, tilt) in ((.046, .165, -.105, .098, .26),):
        def P(u, v, t):
            return sh @ Vector((sx * u, v, t - (u - .046) * tilt))
        for t0, t1, m, i in ((0, .010, IRON, 0), (.010, .016, OX, .012)):
            skin(bm, [[P(u, v, t) for u, v in ((u0 + i, v0 + i), (u1 - .03 - i, v0 + i), (u1 - i, v0 + .04 + i * .6), (u1 - i, v1 - .03 - i * .6), (u1 - .04 - i, v1 - i), (u0 + i, v1 - i))] for t in (t0, t1)], m)
        for u, v in ((u0 + .022, v0 + .022), (u0 + .022, v1 - .022), (u1 - .042, v0 + .024), (u1 - .050, v1 - .020)):
            turned(bm, Matrix.Translation(P(u, v, .012)) @ frame((0, 0, 0), F, Z), [(.006, 0), (.006, .007), (.004, .009)], BRASS, 8)
        rod(bm, (sx * .075, -.448, AX), (sx * .050, -.255, AX), .008, ASH, 8)
plate(bm, sh, 0, -.078, .105, .054, .012, IRON, .005, base=0)
plate(bm, sh, 0, .058, .105, .026, .012, IRON, .005, base=0)
grip(bm, (0, .004, .050), (0, .030, -.062), .0195)                            # pistol grip, trigger and guard
skin(bm, [[Vector((-.007, y, z)), Vector((.007, y, z)), Vector((.007, y - .006, z + .001)), Vector((-.007, y - .006, z + .001))]
          for y, z in ((-.030, .046), (-.034, .030), (-.028, .014))], BRASS)
path_ = [(-.012, -.010), (-.040, -.008), (-.062, .012), (-.064, .050)]
for (ya, za), (yb, zb) in zip(path_, path_[1:]):
    rod(bm, (0, ya, za), (0, yb, zb), .0045, ASH, 8)
rod(bm, (0, .115, AX), (0, .160, AX), .020, ASH, 14)                           # recoil strut and broad shoulder pad
skin(bm, [sec(.030, .040, .150, .010, .142), sec(.040, .010, .165, .016, .156), sec(.040, .010, .165, .016, .176), sec(.034, .020, .156, .016, .186)], [SCORCH, IRON, OX], (SCORCH, OX))
grip(bm, (0, -.245, .056), (0, -.245, -.062), .0185)                          # fore handle, square to the bore
turned(bm, frame((0, -.245, -.062), -Z, Y), [(.021, 0), (.021, .008), (.014, .013)], BRASS, 14)
for x in (-.052, .052):
    s = 1 if x > 0 else -1
    fr = frame((x, .03, AX), s * X, Z)
    plate(bm, fr, 0, 0, .13, .066, .007, OX, .003, base=-.004)
    for i in range(3):
        plate(bm, fr, (i - 1) * .030, 0, .018, .034, .010, CORE if i == 1 else SOOT, .002, base=0)
    bolts(bm, fr, [(-.074, .038), (.074, .038), (-.074, -.038), (.074, -.038)], .005)
skin(bm, [[Vector((x, y, z)) for x, y in ((-.012, .06), (.012, .06), (.012, -.03), (-.012, -.03))] for z in (.158, .172)], ASH)      # sight rail with an open rear notch
for x in (-.013, .013):
    skin(bm, [[Vector((x + a, y, z)) for a, y in ((-.004, .056), (.004, .056), (.004, .044), (-.004, .044))] for z in (.168, .200)], ASH)
skin(bm, [[Vector((a, y, z)) for a, y in ((-.0025, -.240), (.0025, -.240), (.0025, -.255), (-.0025, -.255))] for z in (.160, .197)], BRASS)
finish(bm, "LongAnswerBody", top)
bm = bmesh.new()                                                               # drum: six thick cartridges in an open cage, turning on the frame
DR = .058
turned(bm, along(.060), [(.030, 0), (.030, .120)], SCORCH, 16)
for y in (.058, -.052):
    turned(bm, along(y), [(.076, 0), (.079, .003), (.079, .009), (.076, .012)], [ASH, ASH, ASH], 24)
for k in range(6):
    a = 2 * math.pi * k / 6 + math.pi / 2
    x, z = DR * .82 * math.cos(a), DR * .82 * math.sin(a)
    turned(bm, along(.048, x, z), [(.0215, 0), (.0215, .012), (.0200, .014), (.0200, .078), (.0185, .092), (.010, .100)], [BRASS, BRASS, OX, OX, ASH], 16, caps=(BRASS, ASH))
    turned(bm, along(.064, x, z), [(.008, 0), (.008, .004)], CORE, 10)
drum = finish(bm, "LongAnswerDrum", top)
drum.location = (0, -.140, AX - DR * .82)
bm = bmesh.new()                                                               # charging bolt on the right side
rod(bm, (0, 0, 0), (-.030, 0, 0), .006, ASH, 10)
turned(bm, frame((-.028, 0, 0), -X, Z), [(.010, 0), (.011, .004), (.011, .018), (.007, .022)], BRASS, 12)
bolt = finish(bm, "LongAnswerBolt", top)
bolt.location = (-.050, -.030, .145)
key(drum, "rotation_euler", ((1, (0, 0, 0)), (8, (0, 0, 0)), (17, (0, math.radians(64), 0)), (20, (0, math.radians(60), 0)), (25, (0, math.radians(60), 0))))
to_track(drum, "Drum_Cycle")
key(bolt, "location", ((1, (-.050, -.030, .145)), (7, (-.050, .055, .145)), (17, (-.050, .055, .145)), (21, (-.050, -.030, .145)), (25, (-.050, -.030, .145))))
to_track(bolt, "Drum_Cycle")
grip_mark(top, "Grip_Main", (0, .012, -.004), (0, -1, -.23), (0, -.23, 1))
grip_mark(top, "Grip_Off", (0, -.245, -.004), F, UP)
mark(top, "Muzzle", (0, -.572, AX))
mark(top, "Holster", (0, .06, .165))
helper_box("Collision_LongAnswerBody", (-.06, .06), (-.31, .19), (-.02, .17), top)
helper_box("Collision_LongAnswerBarrel", (-.165, .165), (-.57, -.31), (0, .205), top)
helper_box("Collision_LongAnswerGrips", (-.025, .025), (-.285, .055), (-.075, -.02), top)
tools["long_answer"] = top

# ---------------------------------------------------------------- Plain Hearing, the hull tester
top = empty("PlainHearing", .2)
bm = bmesh.new()
BZ = .075                                                                      # sounding tube height over the grip
turned(bm, along(.045, 0, BZ), [(.034, 0), (.044, .010), (.044, .055), (.050, .060), (.050, .130), (.044, .136), (.038, .165), (.038, .185)],
       [ASH, IRON, BRASS, IRON, BRASS, SCORCH, ASH], 24, caps=(SOOT, SOOT))
for k in range(3):                                                             # clamp foot: three braced claws with wide pads
    m = along(-.115, 0, BZ) @ Matrix.Rotation(2 * math.pi * k / 3 + math.pi / 2, 4, "Z")
    for (r0, y0), (r1, y1), w in (((.034, .0), (.070, .045), .011), ((.070, .045), (.066, .092), .010)):
        skin(bm, [[m @ Vector((r + dr, dw, y)) for dr, dw in ((-.008, -w), (.008, -w), (.008, w), (-.008, w))] for r, y in ((r0, y0), (r1, y1))], SCORCH)
    turned(bm, m @ Matrix.Translation((.070, 0, .045)) @ Matrix.Rotation(math.pi / 2, 4, "X"), [(.011, -.015), (.011, .015)], BRASS, 12)
    turned(bm, m @ Matrix.Translation((.064, 0, .092)), [(.014, -.004), (.022, 0), (.022, .008), (.019, .011)], [ASH, ASH, OX], 16)
grip(bm, (0, .018, .036), (0, .032, -.068), .0185)
turned(bm, frame((0, .032, -.068), Vector((0, .13, -1)), Y), [(.022, 0), (.022, .010), (.015, .015)], BRASS, 14)
rod(bm, (0, -.050, .038), (0, -.050, -.040), .006, ASH, 10)                    # knuckle guard
rod(bm, (0, -.050, -.040), (0, .030, -.058), .006, ASH, 10)
dial_fr = frame((0, .012, BZ + .050), Vector((0, .55, .84)), Vector((0, -.84, .55)))     # dial leans back toward the reader
turned(bm, dial_fr, [(.030, -.030), (.052, -.004), (.056, .002), (.056, .016), (.050, .021), (.046, .021), (.046, .015)], [SCORCH, IRON, IRON, BRASS, BRASS, SOOT], 32, caps=(SCORCH, SOOT))
for k in range(11):
    r = dial_fr @ Matrix.Rotation(math.radians(210 - 24 * k), 4, "Z")
    plate(bm, r, .037, 0, .013 if k % 5 == 0 else .008, .0035, .0172, CORE if k > 7 else BRASS, .0005, base=.014)
for s in (-1, 1):
    fr = frame((s * .050, -.045, BZ), s * X, Z)
    plate(bm, fr, 0, 0, .046, .030, .006, OX, .003, base=-.006)
    bolts(bm, fr, [(-.016, 0), (.016, 0)], .004, .008)
finish(bm, "PlainHearingBody", top)
bm = bmesh.new()                                                               # striker rod through the tube, with a cocking knob behind
turned(bm, along(.0), [(.010, -.075), (.010, .125), (.016, .128), (.018, .134), (.018, .150), (.011, .158)], [ASH, ASH, BRASS, ASH, ASH], 16)
turned(bm, along(.062), [(.010, -.004), (.019, 0), (.019, .012), (.013, .016)], OX, 14)
striker = finish(bm, "PlainHearingStriker", top)
striker.location = (0, .010, BZ)
bm = bmesh.new()
skin(bm, [[Vector((x, y, z)) for x, y in ((-.004, -.010), (.004, -.010), (.0012, .038), (-.0012, .038))] for z in (0, .003)], CORE)
turned(bm, frame((0, 0, 0), Z, Y), [(.007, -.002), (.007, .005)], BRASS, 12)
needle = finish(bm, "PlainHearingNeedle", top)
needle.matrix_local = dial_fr @ Matrix.Translation((0, 0, .0185))
base_ = needle.rotation_euler.copy()
turn_ = lambda deg: (dial_fr.to_3x3() @ Matrix.Rotation(math.radians(deg), 3, "Z")).to_euler("XYZ", base_)
key(striker, "location", ((1, (0, .010, BZ)), (13, (0, .034, BZ)), (17, (0, .034, BZ)), (20, (0, -.052, BZ)), (24, (0, .006, BZ)), (30, (0, .010, BZ)), (61, (0, .010, BZ))))
to_track(striker, "Strike_Test")
key(needle, "rotation_euler", ((1, turn_(118)), (19, turn_(118)), (25, turn_(-88)), (31, turn_(-34)), (37, turn_(-62)), (43, turn_(-50)), (61, turn_(-52))))
to_track(needle, "Strike_Test")
needle.rotation_euler = turn_(118)
grip_mark(top, "Grip_Main", (0, .025, -.014), (0, -1, -.14), (0, -.14, 1))
mark(top, "Sensor", (0, -.218, BZ))
mark(top, "Holster", (0, -.03, BZ + .05))
helper_box("Collision_PlainHearing", (-.075, .075), (-.22, .10), (-.085, .19), top)
tools["plain_hearing"] = top

counts = {}
for name, top in tools.items():
    for ob in top.children_recursive:
        if ob.type == "MESH":
            unwrap([ob])
    export(top, name + ".glb")
    counts[name] = tri_count(top), [round(max(v) - min(v), 2) for v in zip(*[(o.matrix_world @ v.co)[:] for o in top.children_recursive if o.type == "MESH" and not is_helper(o)
                                                                                                  for v in o.data.vertices])]
print("BUILD OK triangles and size", counts)
for top in tools.values():                                                     # everything at rest on screen
    for ob in top.children_recursive:
        if ob.animation_data:
            for t in ob.animation_data.nla_tracks:
                t.mute = True

# ---------------------------------------------------------------- renders
studio()
cam = camera_and_look()
LAY = {"threshold": ((-.46, .10, .66), (math.radians(0), math.radians(90), math.radians(58))), "long_answer": ((.02, .14, .575), (0, 0, math.radians(52))),
       "plain_hearing": ((.56, -.02, .585), (0, 0, math.radians(48)))}
bm = bmesh.new()
block(bm, (-1.05, 1.05), (-.55, .55), (.36, .44), SCORCH, .015)
bench_ = finish(bm, "Bench", None)
for name, top in tools.items():
    top.location, top.rotation_euler = LAY[name]
    bpy.context.view_layer.update()
    low = min((o.matrix_world @ v.co).z for o in top.children_recursive if o.type == "MESH" and not is_helper(o) for v in o.data.vertices)
    top.location.z += .441 - low
cam.data.lens = 50
aim(cam, (.20, -2.15, 1.60), (.10, .04, .52))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "equipment.blend"), compress=True)
if not ONLY or "19_equipment" in ONLY:
    shoot(OUT, "19_equipment")
if not ONLY or "20_equipment_held" in ONLY:
    bench_.hide_render = True
    # each tool is set where a Brannoc would use it, then the hands reach for its real grips
    HELD = {"threshold": (-1.05, frame((-.15, -.378, .83), (-.40, .85, .10), -Vector((.74, -.34, .56))), {"R": (-.7, .5, -.6), "L": (.9, .1, -.6)}, 0),
            "long_answer": (0, Matrix.Translation((-.115, -.325, 1.05)), {"R": (-.75, .1, -.65), "L": (.6, 0, -.8)}, -40),
            "plain_hearing": (1.05, Matrix.Translation((-.16, -.40, 1.02)) @ Matrix.Rotation(math.radians(12), 4, "Z"), {"R": (-.6, .2, -.8)}, 0)}
    for name, (x, m, elbows, twist) in HELD.items():
        rig, pieces, _ = people.crew()
        rig["suffix"] = "_" + name
        for t in "LR":
            next(o for o in rig.children if o.name.startswith(f"Hand_{t}")).name = f"Hand_{t}_{name}"
        rig.location.x, rig.rotation_euler.z = x, math.radians(22)
        top = tools[name]
        bpy.context.view_layer.update()
        top.matrix_world = rig.matrix_world @ m
        bpy.context.view_layer.update()
        marks = {o.name.split(".")[0]: o for o in top.children}
        grips = {"R": marks["Grip_Main"].matrix_world @ CREW_HAND}
        if "Grip_Off" in marks:
            grips["L"] = marks["Grip_Off"].matrix_world @ CREW_HAND
        inv = rig.matrix_world.inverted()
        for t in grips:                                                        # a round handle can be taken from any side: turn the fist toward its own elbow
            if t == "L" or name == "threshold":
                g = inv @ grips[t]
                shoulder = Vector((SHOULDER.x if t == "L" else -SHOULDER.x, .05, 1.05))
                axis_ = g.to_3x3() @ Y
                grips[t] = rig.matrix_world @ frame(g.translation, shoulder - g.translation - axis_ * (shoulder - g.translation).dot(axis_), axis_)
        rig.animation_data.action = bpy.data.actions.new("Hold_" + name)
        miss = hold_at(rig, 1, STAND, grips, elbows, {"chest": [(Z, twist)], "head": [(Z, -twist), (X, 6 if name == "plain_hearing" else 0)]})
        print("GRIP CHECK", name, "hand misses grip by", round(miss * 1000, 1), "mm")
        dg = bpy.context.evaluated_depsgraph_get()                             # posed body against the tool: only hands and shoulder pad may touch
        posed = pieces[0].evaluated_get(dg).to_mesh()
        torso_ = {g.index for g in pieces[0].vertex_groups if g.name in ("hips", "spine", "chest", "head", "neck")}
        body_ = BVHTree.FromPolygons([pieces[0].matrix_world @ v.co for v in posed.vertices],
                                     [f.vertices[:] for f in posed.polygons if all(sum(g.weight for g in posed.vertices[i].groups if g.group in torso_) > .6 for i in f.vertices)])
        print("GRIP CLASH CHECK", name, [n for n, t in trees([o for o in top.children if o.type == "MESH" and not is_helper(o)]) if t.overlap(body_)] or "clear of the body")
    cam.data.lens = 40
    aim(cam, (.40, -3.5, 1.30), (0, 0, .80))
    shoot(OUT, "20_equipment_held")
