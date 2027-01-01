"""The transporter room of the Common Resolve: where guests come aboard, and where landing parties leave.

    python tools/run_blender.py common-resolve/build_transporter.py      writes common_resolve_transporter.glb

Axes as in the ship: bow -Y, port +X, up +Z, with the origin on the floor in the middle of the room; Ship_Origin says where the ship's own origin lies.
Door_32 of common_resolve_hallways.glb closes the opening in the -X wall. Transporter_Energize lights the pads and runs the scan ring up and down once.
"""
import math
import os
import sys

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
import interior_kit as kit  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from interior_kit import T3, Matrix, Shell, Vector, X, Y, Z, block, clip, convex, empty, facing, finish, flat_at, framed, loft, pivot, revolve, rounded, sweep  # noqa: E402, F401

OUT = os.environ.get("HALLS_OUT", HERE)
SHIP_AT = Vector((6.2, -96.15, -10.6))           # the middle of this room in the ship
A, B, H = 4.60, 4.65, 3.0                        # half the room in x and y, and its height
DOOR = (-A, -1.35)
STAGE = Vector((2.05, -1.35, 0))                 # the platform stands straight ahead of whoever comes in
DESK = Vector((-1.25, 2.55, 0))                  # the operator sees the pads and the door
TOP = .32

kit.start()
root = kit.new_root("CommonResolveTransporter")
lamps = room_lamps.Lamps(root)


def lit(x, y):                                   # light over the two ways in, dark above the platform
    return abs(y) > B - .5 and -3.6 < x < .4 or x < -A + .5 and .2 < y < 3.6


S = Shell([(-A, -B), (A, -B), (A, B), (-A, B)], 0, H, kit.profile(H, "BLUE"), [dict(at=DOOR, w=1.90, z0=0, z1=2.25)], convex=.20, runner=.75,
          look=lambda key, x, y: "TINT" if key == "LIT" and not lit(x, y) else key, marks=[(0, -3.6), (0, .4), (1, .2), (1, 3.6)], seams=1.15)
S.build("Room")
S.collide("Room")
wall = lambda x, y, up: S.at(x, y) @ facing((0, 0, up), -Y)     # noqa: E731

# ================================================================ the platform: two steps, seven pads
b = bmesh.new()
m = Matrix.Translation(STAGE)
rows = []
for r, z in ((2.36, .16), (2.02, TOP)):          # each step has a dark foot, a blue line under its edge and a bronze nosing
    rows += [(r - .050, z - .158, "DARK"), (r - .050, z - .070, "SIGNAL"), (r - .050, z - .050, "DARK"), (r - .050, z - .036, "SHADE"), (r - .006, z - .034, "SHADE"), (r, z - .028, "BRONZE"), (r, z - .006, "BRONZE"), (r - .006, z, "BRONZE"),
             (r - .045, z, "GREY" if z < .2 else "GREY")]
rows += [(1.60, TOP, "GREY"), (1.56, TOP, "BRONZE"), (1.55, TOP + .002, "BRONZE"), (1.54, TOP, "GREY"), (.02, TOP, "GREY")]
revolve(b, [(r, z) for r, z, _ in rows], [getattr(kit, k) for _, _, k in rows], m, 96, closed=False)
bmesh.ops.contextual_create(b, geom=[e for e in b.edges if e.is_boundary and (e.verts[0].co - STAGE).to_2d().length < .05])
PADS = [Vector((1.06 * math.cos(math.radians(60 * k + 30)), 1.06 * math.sin(math.radians(60 * k + 30)), 0)) for k in range(6)] + [Vector()]
for p in PADS:                                   # a pad: a bronze ring, a dark lens in rings, and ribs for grip
    q = T3(*(STAGE + p)) @ T3(0, 0, TOP)
    revolve(b, [(.455, -.004), (.455, .005), (.450, .009), (.425, .009), (.420, .005), (.420, .002), (.330, .002), (.328, .005), (.318, .005), (.316, .002), (.06, .002), (.058, .006), (0, .006)],
            [kit.BRONZE] * 5 + [kit.DARK, kit.SHADE, kit.SHADE, kit.SHADE, kit.TINT, kit.BRONZE, kit.BRONZE], q, 56, closed=False)
    for k in range(18):
        a = math.radians(20 * k)
        rounded(b, q @ Matrix.Rotation(a, 4, "Z") @ T3(.375, 0, .003), (.060, .020, .006), kit.SHADE, .002, 1)
finish(b, "Platform", recalc=False)
for r, z in ((2.35, .16), (2.02, TOP)):
    convex(f"Collision_Platform_{1 if z < .2 else 2}", [STAGE + Vector((r * math.cos(a), r * math.sin(a), h)) for a in [k * math.pi / 12 for k in range(24)] for h in (-.1, z)])
for k, p in enumerate(PADS, 1):
    o = empty(f"Pad_{k:02d}", STAGE + p + Z * TOP, (-1, 0, 0))
    o["radius_m"] = .42

# what lights up when it works
glow = {}
b = bmesh.new()
for p in PADS:
    revolve(b, [(.312, 0), (.066, 0)], kit.FIELD, T3(*p), 48, closed=False)
    revolve(b, [(.418, 0), (.334, 0)], kit.COOL, T3(*p), 48, closed=False)
on = finish(b, "Transporter_Pads_Glow", None, STAGE + Z * (TOP + .0068), recalc=False)
b = bmesh.new()                                  # a ring that scans whoever stands there
revolve(b, [(1.640, -.030), (1.655, -.022), (1.655, .022), (1.640, .030), (1.560, .030), (1.545, .022), (1.545, .014)], [kit.SHADE] * 4 + [kit.BRONZE] * 2, Matrix(), 96, closed=False)
revolve(b, [(1.545, .014), (1.538, .010), (1.538, -.010), (1.545, -.014)], kit.FIELD, Matrix(), 96, closed=False)
revolve(b, [(1.545, -.014), (1.545, -.022), (1.560, -.030), (1.640, -.030)], [kit.BRONZE, kit.BRONZE, kit.SHADE], Matrix(), 96, closed=False)
scan = pivot("Transporter_Ring", STAGE + Z * 2.545)
finish(b, "Transporter_Ring_Mesh", scan)
clip("Transporter_Energize", on, "location", [(1, tuple(STAGE + Z * (TOP - .03))), (10, tuple(STAGE + Z * (TOP + .0068))), (80, tuple(STAGE + Z * (TOP + .0068))), (90, tuple(STAGE + Z * (TOP - .03)))])
hi, lo = tuple(STAGE + Z * 2.545), tuple(STAGE + Z * (TOP + .10))
clip("Transporter_Energize", scan, "location", [(1, hi), (10, hi), (42, lo), (48, lo), (80, hi), (90, hi)])

# ================================================================ above it: the emitter that matches the pads, in a deep dark crown
b = bmesh.new()
c = T3(STAGE.x, STAGE.y, 0)
crown = [(2.02, H - .015, "SHADE"), (2.02, H - .060, "BRONZE"), (2.00, H - .078, "SHADE"), (1.86, H - .250, "SHADE"), (1.84, H - .375, "BRONZE"), (1.825, H - .385, "BRONZE"), (1.700, H - .385, "DARK"), (1.690, H - .375, "DARK"), (1.690, H - .30, "DARK"), (.02, H - .30, "DARK")]
revolve(b, [(r, z) for r, z, _ in crown], [getattr(kit, k) for _, _, k in crown], c, 96, closed=False)
for p in PADS:
    q = c @ T3(p.x, p.y, H - .30) @ Matrix.Rotation(math.pi, 4, "X")
    revolve(b, [(.300, -.004), (.300, .030), (.292, .038), (.262, .038), (.252, .028), (.235, .010), (.205, .010)], [kit.SHADE, kit.SHADE, kit.BRONZE, kit.BRONZE, kit.SHADE, kit.SHADE], q, 48, closed=False)
    revolve(b, [(.205, .010), (.160, .012), (.155, .016), (.06, .016), (0, .014)], [kit.LIT, kit.LIT, kit.TINT, kit.TINT], q, 48, closed=False)
for k in range(6):                               # power comes in through six arms
    a = math.radians(60 * k)
    q = c @ Matrix.Rotation(a, 4, "Z") @ T3(0, 0, H - .325)
    rounded(b, q @ T3(1.03, 0, 0), (1.28, .10, .06), kit.SHADE, .012)
    for x in (.72, 1.34):
        rounded(b, q @ T3(x, 0, -.032), (.10, .13, .012), kit.BRONZE, .004)
finish(b, "Crown", recalc=False)

# behind it: a curved wall of field coils
b = bmesh.new()
r0 = 2.30
arc = [math.radians(q) for q in kit.np.linspace(-62, 62, 32)]
loft(b, [[STAGE + Vector((r * math.cos(a), r * math.sin(a), z)) for a in arc] for r, z in ((r0 + .06, .02), (r0 + .06, 2.50), (r0 + .03, 2.56), (r0 - .28, 2.62), (r0 - .30, 2.70))], kit.PEARL, closed=False, cap=False)
for k in range(9):
    a = math.radians(-56 + 14 * k)
    q = c @ Matrix.Rotation(a, 4, "Z") @ T3(r0 - .02, 0, 1.42)
    rounded(b, q, (.17, .16, 2.26), kit.SHADE, .030, 3)
    rounded(b, q @ T3(-.086, 0, 0), (.012, .050, 2.02), kit.DARK, .004)
    rounded(b, q @ T3(-.0925, 0, 0), (.008, .018, 1.94), kit.SIGNAL, .003, 1)
    for z in (-.92, -.30, .32, .94):
        rounded(b, q @ T3(-.030, 0, z), (.19, .19, .060), kit.BRONZE, .010)
finish(b, "FieldCoils", recalc=True)
for k in range(5):
    a = math.radians(-50 + 25 * k)
    block(f"Collision_FieldCoils_{k + 1}", c @ Matrix.Rotation(a, 4, "Z") @ T3(r0 + .05, 0, 1.35), (.30, 1.02, 2.7))

# ================================================================ the operator's console: three sides round one pair of hands
desk = pivot("Console", DESK)
aim = math.atan2(STAGE.y + .5 - DESK.y, STAGE.x - DESK.x)
cos = math.cos(math.radians(25))
b = bmesh.new()
form = [(.64, .09), (.62, .60), (.545, .86), (.520, .905), (.524, .935), (.548, .950), (.930, 1.085), (.965, 1.090), (.990, 1.070), (1.000, 1.030), (.955, .32), (.935, .12), (.900, .10), (.900, 0), (.68, 0), (.68, .09)]
loops = []
for k, a in enumerate((-75, -25, 25, 75)):
    d = Vector((math.cos(aim + math.radians(a)), math.sin(aim + math.radians(a)), 0))
    loops.append([d * r / cos + Z * z for r, z in form])
skin = [kit.PEARL, kit.PEARL, kit.EDGE, kit.EDGE, kit.EDGE, kit.DARK, kit.EDGE, kit.EDGE, kit.EDGE, kit.PEARL, kit.PEARL, kit.DARK, kit.DARK, kit.DARK, kit.DARK, kit.PEARL]
loft(b, loops, lambda i, k: skin[k % len(skin)])
kit.soften(b, .008, 2, 50)
for k, pic in ((-1, "TARGET"), (0, "PADS"), (1, "KEYS")):
    a = aim + math.radians(50 * k)
    d = Vector((math.cos(a), math.sin(a), 0))
    n = (Z * .382 - d * .135).normalized()
    at = d * .739 + Z * 1.0175
    f = facing(at + n * .0005, n, d * .382 + Z * .135)
    framed(b, flat_at(f @ T3(-.245, -.172, 0)), .49, .344, pic, r=.018, rim=.009, high=.007, bend=1, mat=kit.BRONZE)
    for s in (1, -1):
        for j in range(3):
            kit.button(b, f @ T3(s * .285 * (1 - .10 * (j < 1)), -.10 + .09 * j, .001), .011, kit.FIELD if j else kit.LIT)
    g = d * .962 + Z * .62                       # the front: a plate with the rail that a guest or a wounded crewman holds on to
    fn = (d * 1 - Z * .063).normalized()
    f = facing(d * .9785 + Z * .68, fn)
    kit.plate(b, flat_at(f @ T3(-.34, -.30, 0)), .68, .56, kit.BLUE, .006, .03, pull=False)
    kit.sweep(b, kit.smooth([f @ Vector(p) for p in ((-.30, .305, -.01), (-.295, .305, .045), (.295, .305, .045), (.30, .305, -.01))], 5), .013, kit.BRONZE, 14)
    f = facing(d * .618 + Z * .36, (-d.x, -d.y, .02))       # the operator's side: service panels, a vent, and a bar to hook the feet under
    kit.plate(b, flat_at(f @ T3(-.24, -.16, .002)), .48, .30, kit.SHADE, .006, .02, pull=False)
    kit.vent(b, flat_at(f @ T3(-.17, -.10, .008)), .34, .16, 5)
    kit.sweep(b, [d * .565 + Vector((-d.y, d.x, 0)) * .235 * s + Z * .17 for s in (1, -1)], .014, kit.BRONZE, 14)
    for s in (1, -1):
        kit.sweep(b, [d * .565 + Vector((-d.y, d.x, 0)) * .20 * s + Z * .17, d * .645 + Vector((-d.y, d.x, 0)) * .20 * s + Z * .17], .010, kit.SHADE, 12)
f = facing(Vector((math.cos(aim), math.sin(aim), 0)) * .9845 + Z * .64, (math.cos(aim), math.sin(aim), -.063))
kit.sign(b, f, "Transporter", .56)
finish(b, "Console_Desk", desk)
block("Collision_Console_0", Matrix.Translation(DESK) @ Matrix.Rotation(aim, 4, "Z") @ T3(.79, 0, .55), (.42, .84, 1.1))
for s in (1, -1):
    block(f"Collision_Console_{1 if s > 0 else 2}", Matrix.Translation(DESK) @ Matrix.Rotation(aim + s * math.radians(50), 4, "Z") @ T3(.79, 0, .55), (.42, .84, 1.1))
fwd = Vector((math.cos(aim), math.sin(aim), 0))
empty("Stand_01", DESK, fwd)
empty("Interact_01", DESK, fwd)
# ================================================================ the way in: a marked line from the door to the steps, and where the host stands
b = bmesh.new()
for s in (1, -1):
    y = DOOR[1] + s * .78
    kit.box(b, (-2.20, y, .0015), (4.0, .035, .009), kit.BRONZE, .002)
finish(b, "WayIn", recalc=False)
empty("Stand_02", (-1.9, -3.0, 0), (.25, 1, 0))  # the host and an officer, one on each side of the way in
empty("Stand_03", (-3.1, .15, 0), (.25, -1, 0))
empty("Stand_04", (-.95, -1.35, 0), (-1, 0, 0))  # the guest
empty("Entry_01", (-A + .6, DOOR[1], 0), (1, 0, 0))

# ================================================================ along the walls
b = bmesh.new()
kit.board(b, wall(-A, 1.45, 1.66), "GUESTS", 1.40)
kit.board(b, wall(-2.4, B, 1.68), "WATCH", 2.30)
for k, x in enumerate((-2.95, -2.345), 1):       # air and rescue, then fire
    kit.stores(b, S.at(x, -B), f"Collision_Locker_{k}", None, k == 2)
kit.print_(b, wall(-3.75, -B, 1.60), "DRILL", .60, .478, "SHADE")
kit.sign(b, wall(-A, -2.75, 1.70), "Transporter", .50)
for x, y, up in ((-A, .35, .56), (-A, -3.30, .56), (-2.4, B, .56), (.48, -B, 1.32), (A, -3.55, .56), (A, 3.1, .56)):      # battery lamps show the steps and the way out
    kit.battery(b, wall(x, y, up))
skip = [(-A, DOOR[1], 2.2)]
CAB = [.95, 1.75, 2.55, 3.35]
S.handrail(b, [(2.15, B, 3.5), (-2.65, -B, 1.25)])
for x in CAB:                                    # the pattern stores: what a traveller is, for the moment in between
    q = T3(x, B - .005, 0)
    kit.box(b, (x, B - .26, .05), (.72, .46, .10), kit.DARK, .006)
    rounded(b, q @ T3(0, -.28, 1.13), (.76, .54, 2.06), kit.PEARL, .035, 3)
    f = q @ facing((0, -.55, 0), -Y)
    framed(b, flat_at(f @ T3(-.11, 1.02, .0005)), .22, .86, r=.10, rim=.024, high=.014, fill=kit.TINT, bend=1, mat=kit.BRONZE)
    rounded(b, f @ T3(0, 1.45, .008), (.030, .68, .010), kit.FIELD, .004, 1)
    for z in (1.20, 1.45, 1.70):
        rounded(b, f @ T3(0, z, .012), (.19, .018, .010), kit.SHADE, .003)
    kit.plate(b, flat_at(f @ T3(-.29, .24, 0)), .58, .58, kit.SHADE, .008, .03, pull=False)
    kit.vent(b, flat_at(f @ T3(-.20, .33, .008)), .40, .20, 6)
    kit.pull(b, f @ T3(0, .68, .008), .18)
    for s in (1, -1):
        rounded(b, f @ T3(s * .34, 1.13, .002), (.030, 1.84, .010), kit.SHADE, .003)
    kit.sweep(b, kit.smooth([Vector(p) for p in ((x, B - .30, 2.14), (x, B - .30, 2.36), (x, B - .22, 2.47), (x, B + .02, 2.50))], 6), .055, kit.SHADE, 20)
    for z in (2.17, 2.30):
        revolve(b, [(.056, -.012), (.070, -.012), (.070, .012), (.056, .012)], kit.BRONZE, T3(x, B - .30, z), 28, closed=False)
finish(b, "Fittings")
block("Collision_PatternStores", T3(2.15, B - .28, 1.1), (3.2, .56, 2.2))
empty("Interact_02", (2.15, B - 1.05, 0), (0, 1, 0))
for x in (-.35, 1.30):
    kit.bench(S.at(x, -B), 1.50)

# light that is aimed: at the steps, the operator, the way in
b = bmesh.new()
spots = []
for x, y, to, w in ((-3.55, -1.35, (-3.75, -1.35, 0), 16), (-1.75, -1.35, (-1.2, -1.35, .2), 16), (-1.9, 3.2, (DESK.x + .25, DESK.y - .1, 1.0), 18), (2.15, 3.15, (2.15, B - .5, 1.0), 12), (-2.65, -3.55, (-2.65, -B, 1.2), 12), (.45, -3.75, (.45, -B + .3, .4), 9)):
    q = T3(x, y, H - .02) @ Matrix.Rotation(math.pi, 4, "X")
    kit.downlight(b, q)
    spots.append((Vector((x, y, H - .024)), Vector(to), w))
finish(b, "Downlights")

empty("Ship_Origin", -SHIP_AT, (0, -1, 0))
kit.tidy(root)
solid_room.close(root, also=[(x, y, z) for x in (-3.9, -2.2, 0, 1.6, 3.9) for y in (-3.8, -1.35, 1.0, 3.6) for z in (1.0, 1.7)])
kit.strips(lamps, "Room_Walls", "Ceiling", "Cabin light", 200, 8, alert="dim")
kit.ceiling(lamps, "Room_Walls", "Panels", S, 3.2, 5)
kit.strips(lamps, "Room_Walls", "Cove", "Signal light", 24, 10, color=(.45, .65, 1), alert="red")
for p, to, w in spots:
    d = (to - p).normalized()
    lamps.add("Work", room_lamps.Patch(*(kit.np.array(v) for v in ([p], [d], [.011])), "Downlights/Cabin light"), w * 1.8, shape="disc", toward=d, sizes=(.12, .12), cone=70)
lens = [room_lamps.Patch(*(kit.np.array(v) for v in ([STAGE + p + Z * (H - .32)], [-Z], [.05])), "Crown/Cabin light") for p in PADS]
lamps.add("Pads", lens, 7 * 26, color=(.92, .96, 1), shape="disc", sizes=(.36, .36), cone=60, lift=.24)
coil = [p for p in room_lamps.glowing("FieldCoils", "Signal light") if p.area > .02]
lamps.add("Coils", [room_lamps.joined([p for p in coil if (math.degrees(math.atan2(p.middle[1] - STAGE.y, p.middle[0] - STAGE.x)) + 63) // 42 == k]) for k in range(3)], 24, color=(.45, .65, 1), toward=-X, sizes=(.9, 1.9), shape="panel", alert="red")
lamps.add("Steps", room_lamps.round_(room_lamps.glowing("Platform", "Signal light")[0], 5, (STAGE.x, STAGE.y)), 10, color=(.45, .65, 1), alert="red")
face = DESK + fwd * .75 + Z * 1.03
lamps.add("Screens", room_lamps.Patch(*(kit.np.array(v) for v in ([face], [-fwd * .5 + Z], [.4])), "Console_Desk/Displays"), 4, color=(.50, .70, 1), shape="panel", power_loss="dim", sizes=(.3, 1.2), toward=(-fwd * .6 + Z).normalized())
ready = [p for p in room_lamps.glowing("Fittings", "Emergency light") if p.area > .004]
lamps.add("Emergency", ready, 30 * len(ready), color=(.70, .84, 1), normal="off", alert="off", power_loss="on")
kit.seats()
lamps.report()
kit.export(root, os.path.join(OUT, "common_resolve_transporter.glb"))
