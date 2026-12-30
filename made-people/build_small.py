"""Builds the Tenders' small body: a two-wheeled helper about 0.6 m tall that steers with its wheels and sweeps with its tail.

    python ..\\tools\\run_blender.py build_small.py
Writes tender_small.glb with its clips, and tender_small.movement.json with the speeds a game needs. Clips stay in place.
"""
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

WHEEL, TRACK, AXLE = .150, .178, .150            # radius, half the distance between the wheels, height of the axle
SH, EL, WR = Vector((0, -.158, .325)), Vector((0, -.196, .190)), Vector((0, -.224, .328))
VOICE = [(-.024, .002), (0, 0), (.024, .002)]
BONES = {"root": ((0, 0, .02), (0, 0, .10), None), "body": ((0, 0, AXLE), (0, 0, .30), "root"), "neck": ((0, .005, .395), (0, .005, .445), "body"),
         "head": ((0, .005, .455), (0, .005, .60), "neck"), "brow": ((0, .005, .535), (0, .005, .58), "head"),
         "wheel_L": ((TRACK, 0, AXLE), (TRACK + .06, 0, AXLE), "root"), "wheel_R": ((-TRACK, 0, AXLE), (-TRACK - .06, 0, AXLE), "root"),
         "tail": ((0, .150, .185), (0, .262, .125), "body"), "brush": ((0, .262, .125), (0, .262, .02), "tail"),
         "arm_1": (SH, EL, "body"), "arm_2": (EL, WR, "arm_1"), "arm_3": (WR, WR + Vector((0, -.004, .045)), "arm_2"),
         "grip_L": (WR + Vector((.014, -.004, .040)), WR + Vector((.018, -.004, .085)), "arm_3"), "grip_R": (WR + Vector((-.014, -.004, .040)), WR + Vector((-.018, -.004, .085)), "arm_3")}
for t, sx in (("L", 1), ("R", -1)):
    BONES[f"eye_{t}"] = ((sx * .050, -.10, .530), (sx * .050, -.10, .555), "head")
for i, (u, w) in enumerate(VOICE):
    BONES[f"voice_{i + 1}"] = ((u, -.10, .492 + w), (u, -.10, .512 + w), "head")
BODY = [(.088, .070, .080, 0), (.096, .102, .122, 0), (.13, .124, .152, 0), (.20, .133, .166, 0), (.28, .130, .160, 0), (.345, .112, .134, 0), (.378, .080, .094, 0), (.385, .050, .060, 0)]
HEAD = [(.446, .045, .040, .005), (.453, .076, .064, .005), (.475, .099, .084, .005), (.515, .107, .091, .005), (.555, .104, .089, .005), (.585, .086, .073, .005),
        (.597, .058, .048, .005), (.600, .030, .025, .005)]
E, G, ST, L = "Tender enamel", "Graphite", "Steel", "Tender light"


def skin_of(rows, n, zc, turn=-90.0, flat=False):
    def on(u, w, g):
        _, rx, ry, yc = at_z(rows, zc + w)
        a = math.radians(turn) + u / ((rx + ry) / 2)
        c, s = se(math.cos(a), n), se(math.sin(a), n)
        if flat:                                 # u is then true sideways distance, so small marks keep their shape
            c = min(max(u / rx, -.97), .97)
            s = -(1 - abs(c) ** n) ** (1 / n)
        k = math.hypot(c / rx, s / ry)
        return Vector((rx * c + g * c / rx / k, yc + ry * s + g * s / ry / k, zc + w))
    return on


reset()
material(E, (.62, .58, .50), .15, .45), material(G, (.040, .043, .048), .35, .5), material(ST, (.42, .43, .44), .95, .32)
material("Face glass", (.010, .016, .016), 0, .16), material(L, MINT, 0, .4, 1.1)
material("Turquoise part", (.055, .34, .33), .2, .45), material("Marigold part", (.72, .32, .040), .2, .45), material("Coral part", (.62, .13, .085), .2, .45)
m = Model(.92)
m.stack(BODY, E, ["body"], sides=44, per=3, n=2.4)
belly = skin_of(BODY, 2.4, .235)
m.decal(belly, (0, .0), (.050, .075), G, ["body"], grow=.0025, n=4, sides=36, rings=3)       # where the arm tucks away
for sx in (-1, 1):
    for i in range(3):                           # cooling slots
        m.decal(belly, (sx * .100, .045 - i * .014), (.024, .0042), G, ["body"], grow=.0025, n=4, sides=20, rings=1)
back = skin_of(BODY, 2.4, .275, 90)
m.decal(back, (0, .0), (.034, .034), G, ["body"], grow=.0025, sides=28, rings=2)              # charging socket
m.ring(back(0, 0, .003), Y, .024, .0045, ST, ["body"], sides=24)
m.puck(back(0, 0, .003), Y, .012, .008, L, ["body"], .002, sides=16)
m.puck((0, 0, AXLE), X, .034, .315, G, ["body"], .006)
# wheels: five-sided pattern, so a turn of 72 degrees looks the same
for t, sx in (("L", 1), ("R", -1)):
    c, w = Vector((sx * TRACK, 0, AXLE)), [f"wheel_{t}"]
    color = "Turquoise part" if t == "L" else "Coral part"
    m.tube(c - X * .027, X, [(0, .112, .112), (.001, .132, .132), (.006, .143, .143), (.014, .149, .149), (.027, WHEEL, WHEEL), (.040, .149, .149), (.048, .143, .143), (.053, .132, .132), (.054, .112, .112)],
           G, w, sides=60, per=1)
    out = c + X * sx * .027
    m.tube(out - X * sx * .008, X * sx, [(0, .116, .116), (.010, .114, .114), (.016, .104, .104), (.022, .060, .060), (.024, .020, .020)], color, w, sides=48, per=2)
    m.puck(out + X * sx * .016, X, .030, .016, E, w, .004, sides=28)
    for i in range(5):
        a = math.radians(72 * i + 18)
        q = Vector((0, math.cos(a), math.sin(a)))
        m.puck(out + X * sx * .007 + q * .074, X, .0205, .014, G, w, .003, sides=20)
        m.puck(out + X * sx * .024 + q * .017, X, .0040, .004, ST, w, .001, sides=8)
    m.stack([(0, .01, .01, 0), (.01, .01, .01, 0)], G, ["body"], per=1, sides=8) if False else None
# neck and head, a small copy of the big one's
m.stack([(.360, .036, .036, .005), (.480, .036, .036, .005)], G, ["neck"], per=1, sides=24)
for z in (.399, .417, .435):
    m.ring((0, .005, z), Z, .036, .0085, G, ["neck"], sides=26, tall=.95)
m.stack(HEAD, E, ["head"], sides=48, per=3, n=2.7)
face = skin_of(HEAD, 2.7, .517, flat=True)
m.decal(face, (0, 0), (.083, .0440), G, ["head"], grow=.0035, n=3.2, sides=44, rings=3)
m.decal(face, (0, 0), (.077, .0385), "Face glass", ["head"], grow=.0055, dome=.0015, n=3.2, sides=44, rings=3)
for t, sx in (("L", 1), ("R", -1)):
    m.decal(face, (sx * .050, .010), (.0150, .0180), L, [f"eye_{t}"], grow=.0078, dome=.0012, sides=44, rings=3, sink=-.006)
    m.puck((sx * .107, .005, .535), X, .026, .018, G, ["head"], .004)
    m.puck((sx * .117, .005, .535), X, .015, .010, ST, ["head"], .003, sides=18)
    m.puck((sx * .055, .005, .592), Z, .016, .018, G, ["head"], .003, sides=18)
for i, (u, w) in enumerate(VOICE):
    m.decal(face, (u, w - .024), (.0046, .0036), L, [f"voice_{i + 1}"], grow=.0078, dome=.0006, sides=14, rings=2, sink=-.006)
loops = []
on = skin_of(HEAD, 2.7, 0)
for i in range(23):
    a = lerp(-.150, .150, i / 22)
    taper = 1 - .55 * abs(i / 11 - 1) ** 3
    low, high = .558, .558 + .024 * taper
    loops.append([on(a * .9, low, .004), on(a * .9, low - .001, .011), on(a * .9, low + .004, .0145), on(a * .9, (low + high) / 2, .0145), on(a * .9, high - .003, .012), on(a * .9, high, .008), on(a * .9, high - .002, .003)])
m.loops(loops, "Marigold part", ["brow"])
m.hose([(-.055, .005, .588), (-.055, .005, .609), (-.040, .005, .631), (0, .005, .639), (.040, .005, .631), (.055, .005, .609), (.055, .005, .588)], .0100, G, ["head"], per=5, sides=14)
# tail: a springy stem, and a broom that is also the third foot
m.puck((0, .152, .188), Vector((0, .9, -.35)), .026, .030, G, ["body"], .005)
m.hose([(0, .150, .185), (0, .200, .190), (0, .245, .172), (0, .262, .125)], .0105, ST, ["tail"], per=6, sides=12)
for k, (y, z) in enumerate(((.178, .190), (.200, .190), (.222, .184), (.241, .173))):
    m.ring((0, y, z), Vector((0, 1, (-.1, .0, -.35, -.75)[k])), .0125, .0045, G, ["tail"], sides=14, rnd=6)
m.stack([(.098, .012, .012, .262), (.104, .024, .020, .262), (.126, .021, .018, .262), (.132, .010, .010, .262)], "Turquoise part", ["brush"], sides=24, per=2)
m.stack([(0, .054, .030, .266), (.004, .056, .032, .266), (.05, .040, .025, .264), (.090, .026, .020, .262), (.102, .022, .018, .262)], "Marigold part", ["brush"], sides=28, per=2)
for i in range(-3, 4):                           # bristle lines
    m.hose([(i * .0055, .245, .092), (i * .0095, .2415, .050), (i * .0140, .2375, .006)], .0018, G, ["brush"], per=2, sides=6)
# arm: two links and a two-jaw gripper with a driver between the jaws
m.puck(SH, X, .024, .050, G, ["body"], .005)
d1, d2 = (EL - SH), (WR - EL)
for sx in (-1, 1):
    m.rbox(SH + d1 * .5 + X * sx * .016, (.009, .026, d1.length + .016), E, ["arm_1"], .004, d1.to_track_quat("Z", "Y").to_matrix().to_4x4())
m.puck(EL, X, .020, .046, G, ["arm_1"], .005)
m.puck(EL, X, .011, .050, ST, ["arm_1"], .002, sides=16)
m.tube(EL, d2, [(.008, .013, .013), (.022, .0165, .0165), (d2.length - .022, .0145, .0145), (d2.length - .008, .011, .011)], "Coral part", ["arm_2"], sides=20)
m.blob(WR, (.0165, .0165, .0165), G, ["arm_3"], u=16, v=10)
m.puck(WR + Vector((0, -.003, .030)), Z, .019, .024, E, ["arm_3"], .004, sides=24)
m.tube(WR + Vector((0, -.004, .036)), Z, [(0, .0045, .0045), (.034, .0035, .0035), (.042, .0020, .0020)], ST, ["arm_3"], sides=10)
for t, sx in (("L", 1), ("R", -1)):
    p = WR + Vector((sx * .014, -.004, .038))
    m.hose([p, p + Vector((sx * .012, 0, .018)), p + Vector((sx * .008, 0, .038)), p + Vector((-sx * .004, 0, .052))], .0055, G, [f"grip_{t}"], per=4, sides=10)
arm, pieces = m.rig("TenderSmall", BONES)
extra = [node("Handle", (0, .005, .639), arm, "head"), node("Tool", WR + Vector((0, -.004, .082)), arm, "arm_3", (0, 0, 1)), node("Charge", back(0, 0, .006), arm, "body", (0, 1, 0))]
extra.append(cbox("Collision_Small", (.42, .46, .62), (0, .05, .31), arm))

# ---------------------------------------------------------------- clips: every pose is a function of time, 0 to 1
arm.animation_data_create()
AX, AY, AZ = (1, 0, 0), (0, 1, 0), (0, 0, 1)
sm = lambda u, a, b: (lambda v: v * v * (3 - 2 * v))(min(max((u - a) / (b - a), 0), 1))
bump = lambda u, a, b, c, d: sm(u, a, b) * (1 - sm(u, c, d))
sin = lambda x: math.sin(2 * math.pi * x)
FACE = ["brow", "eye_L", "eye_R", "voice_1", "voice_2", "voice_3"]
WHERE = {}


def clip(name, frames, fn):
    """fn(u) returns {bone: ([(axis, degrees), ...], (x, y, z) shift, size up)}. Axes are the world's."""
    arm.animation_data.action = bpy.data.actions.new(name)
    last = {}
    for f in range(frames + 1):
        pose = fn(f / frames)
        for pb in arm.pose.bones:
            turns, shift, tall = (list(pose.get(pb.name, ())) + [None] * 3)[:3]
            pb.rotation_mode = "QUATERNION"
            rest, q = pb.bone.matrix_local.to_quaternion(), Quaternion()
            for axis, deg in turns or ():
                q = Quaternion(axis, math.radians(deg)) @ q
            now = rest.inverted() @ q @ rest
            if pb.name in last and last[pb.name].dot(now) < 0:
                now.negate()
            last[pb.name] = now
            pb.rotation_quaternion = now
            pb.location = rest.inverted() @ Vector(shift or (0, 0, 0))
            pb.scale = (1, tall or 1, 1)
            pb.keyframe_insert("rotation_quaternion", frame=f + 1)
            pb.keyframe_insert("location", frame=f + 1)
            if pb.name in FACE:
                pb.keyframe_insert("scale", frame=f + 1)
    track(arm, name)


def reach(y, z, wrist=0.0, side=0.0):
    """Turns for the arm so its wrist is at (y, z) in front of the body; wrist is the angle of the gripper, 0 level, + down."""
    a, b = d1.length, d2.length
    g = Vector((0, y, z)) - SH
    r = min(max(g.length, .06), a + b - .002)
    base = math.atan2(g.z, -g.y)                 # angle above straight ahead
    k = math.acos(min(max((a * a + r * r - b * b) / (2 * a * r), -1), 1))
    up = base - k                                # elbow hangs below the line
    e = SH + Vector((0, -math.cos(up) * a, math.sin(up) * a))
    t = SH + g.normalized() * r
    fore = math.atan2(t.z - e.z, -(t.y - e.y))
    r1, r2 = math.atan2(d1.z, -d1.y), math.atan2(d2.z, -d2.y)
    n1, n2, n3 = (-math.degrees(q) for q in (up - r1, fore - r2, math.radians(-wrist) - math.pi / 2))
    return {"arm_1": [[(AX, n1), (AZ, side)]], "arm_2": [[(AX, n2 - n1)]], "arm_3": [[(AX, n3 - n2)]]}


def blend(a, b, w):
    """Mixes two arm poses given as single angles."""
    out = {}
    for k in ("arm_1", "arm_2", "arm_3"):
        p, q = dict(a.get(k, [[]])[0] or []), dict(b[k][0])
        out[k] = [[(ax, lerp(p.get(ax, 0), q[ax], w)) for ax in q]]
    return out


def gaze(u):
    return 14 * bump(u, .10, .16, .34, .40) - 16 * bump(u, .52, .58, .76, .82)


def face_of(blink=0.0, brow=0.0, wide=1.0, talk=None):
    e = wide * (1 - .92 * blink)
    p = {"brow": ([(AX, -brow)],), "eye_L": (None, None, e), "eye_R": (None, None, e)}
    for i in range(3):
        p[f"voice_{i + 1}"] = (None, None, 1 + (3.8 if i == 1 else 2.2) * (talk or 0) * (.6 + .4 * sin(3 * (talk or 0) + i / 3)))
    return p


def idle(u):
    s = sin(u)
    return {"body": ([(AX, 1.4 * s)],), "wheel_L": ([(AX, 2.0 * s)],), "wheel_R": ([(AX, 2.0 * s)],), "neck": (None, (0, 0, .003 * sin(2 * u))),
            "head": ([(AX, -1.4 * s), (AZ, gaze(u)), (AY, .25 * gaze(u))],), "tail": ([(AZ, 9 * sin(2 * u))],), "brush": ([(AX, -1.4 * s)],),
            **face_of(bump(u, .44, .455, .46, .48) + bump(u, .90, .915, .92, .94), 3 * bump(u, .10, .16, .34, .40))}


def move(u):
    return {"body": ([(AX, 4 + 1.0 * sin(2 * u)), (AY, .8 * sin(u))], (0, 0, 0)), "wheel_L": ([(AX, 360 * u)],), "wheel_R": ([(AX, 360 * u)],),
            "neck": (None, (0, 0, .004 * sin(2 * u + .2))), "head": ([(AX, -3), (AY, 1.8 * sin(u + .1))],), "tail": ([(AX, -3), (AZ, 16 * sin(2 * u))],), "brush": ([(AZ, 8 * sin(2 * u - .15))],),
            **face_of(0, 4)}


def turning(way):
    return lambda u: {"body": ([(AY, way * 1.2)],), "wheel_L": ([(AX, -way * 144 * u)],), "wheel_R": ([(AX, way * 144 * u)],), "neck": (None, (0, 0, .003 * sin(2 * u))),
                      "head": ([(AZ, way * 13), (AY, -way * 3)],), "tail": ([(AZ, -way * 20 + 5 * sin(2 * u))],), **face_of(0, 2)}


def work(u):
    """Loosening a fastener on something in front at shin height, with a look up now and then."""
    look = bump(u, .62, .67, .80, .86)
    spin = lerp(0, 720, sm(u, .08, .30)) + lerp(0, 720, sm(u, .36, .58)) - 1440 * sm(u, .64, .84) * 0
    push = .012 * bump(u, .06, .10, .56, .62)
    p = reach(-.335 - push, .235 + .004 * sin(4 * u) * (1 - look), 6, 0)
    p["arm_3"][0].insert(0, (AZ, spin))          # about the driver's own length before the wrist bends
    p.update({"body": ([(AX, 6 - 3 * look + .6 * sin(4 * u) * (1 - look))],), "neck": (None, (0, -.012, .010 + .016 * look)),
              "head": ([(AX, 13 - 20 * look), (AY, 7 * (1 - look) * sin(u)), (AZ, 40 * look)],), "tail": ([(AX, -5), (AZ, 11 * sin(4 * u))],),
              **{f"grip_{t}": ([(AY, s * 14)],) for t, s in (("L", 1), ("R", -1))},
              **face_of(bump(u, .70, .715, .72, .735), 7 * look - 6 * (1 - look), 1 - .16 * (1 - look))})
    return p


STOW = {k: [[(AX, 0), (AZ, 0)] if k == "arm_1" else [(AX, 0)]] for k in ("arm_1", "arm_2", "arm_3")}


def greet(u):
    """A happy wriggle on both wheels, and the arm up to wave."""
    w = bump(u, .04, .20, .78, .97)
    wig = sin(4 * u) * bump(u, .10, .22, .70, .84)
    p = blend(STOW, reach(-.330, .440, -66, -62), w)
    p["arm_3"][0].append((AY, 24 * sin(5 * u) * w))
    p.update({"root": ([(AZ, 9 * wig)],), "wheel_L": ([(AX, -10.7 * wig)],), "wheel_R": ([(AX, 10.7 * wig)],), "body": ([(AX, -4 * w), (AY, 1.5 * wig)],), "neck": (None, (0, 0, .024 * w)),
              "head": ([(AY, 9 * w + 3 * wig), (AZ, -4 * wig), (AX, -3 * w)],), "tail": ([(AX, 4 * w), (AZ, 30 * sin(6 * u) * w)],),
              **face_of(0, 10 * w, 1 - .22 * w, bump(u, .22, .30, .36, .42) + bump(u, .46, .52, .60, .68))})
    return p


def alert(u):
    """Head up at once, a look to each side, then back down."""
    w = bump(u, .02, .10, .82, .98)
    look = 38 * bump(u, .20, .30, .42, .50) - 38 * bump(u, .52, .62, .70, .80)
    return {"body": ([(AX, -2.5 * w)],), "neck": (None, (0, 0, .050 * w)), "head": ([(AZ, look), (AX, -4 * w)],), "tail": ([(AX, 34 * w)],), "brush": ([(AX, 20 * w)],),
            "wheel_L": ([(AX, -3 * w)],), "wheel_R": ([(AX, -3 * w)],), **face_of(0, 13 * w, 1 + .16 * w, bump(u, .10, .13, .15, .20))}


def rest(u):
    b = (1 - math.cos(2 * math.pi * u)) / 2
    return {"neck": (None, (0, 0, -.044 + .004 * b)), "head": ([(AX, 7 - 1.5 * b)],), "tail": ([(AZ, 38)],), "body": ([(AX, .8 * b)],), **face_of(.90 / .92, -17 + 1.5 * b)}


ROLL = 2 * math.pi * WHEEL
clip("Idle", 150, idle), clip("Move", 30, move), clip("Turn_L", 36, turning(1)), clip("Turn_R", 36, turning(-1)), clip("Work", 150, work)
clip("Greet", 75, greet), clip("Alert", 75, alert), clip("Rest", 120, rest)
turn = math.degrees(ROLL * 144 / 360 / TRACK) / (36 / 30)
json.dump(dict(fps=30, clips={"Idle": dict(length_s=5, loops=True), "Move": dict(length_s=1, loops=True, speed_mps=round(ROLL, 4)),
                              "Turn_L": dict(length_s=1.2, loops=True, turn_deg_per_s=round(turn, 2)), "Turn_R": dict(length_s=1.2, loops=True, turn_deg_per_s=-round(turn, 2)),
                              "Work": dict(length_s=5, loops=True, tool_tip_in_front_m=.43, tool_height_m=.235), "Greet": dict(length_s=2.5, loops=False), "Alert": dict(length_s=2.5, loops=False), "Rest": dict(length_s=4, loops=True)},
               note="Move plays at any speed: scale the clip by speed / speed_mps so the wheels never slip. The wheel pattern repeats every 72 degrees, so the turn loops are seamless."),
          open(os.path.join(HERE, "tender_small.movement.json"), "w"), indent=1)
for pb in arm.pose.bones:
    pb.matrix_basis = Matrix()
export(os.path.join(HERE, "tender_small.glb"), [arm, *pieces, *extra], True)
