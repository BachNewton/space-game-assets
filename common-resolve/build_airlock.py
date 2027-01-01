"""The airlock of the Common Resolve: where two people put on their suits, lose the air on purpose, and go outside. One model for all four airlocks.

    python tools/run_blender.py common-resolve/build_airlock.py      writes common_resolve_airlock.glb

The way out is +X, with the origin on the floor in the middle of the room, and +Z up. Ship_Origin_01 to _04 say where the ship's own origin lies when this is
Airlock_01 to _04. The inner doors are Door_15, 16, 28 and 29 of common_resolve_hallways.glb; the outer door belongs to the ship.
Airlock_Depressurize lets the air out: the capsule in its cage swells, the lever turns, the vent closes, and the unbroken bars beside both doors give way to broken ones. Played backward, the air comes in.
Locker_nn_Open opens a suit locker. Locker_nn_Suit is the suit in it: hidden, the locker is empty and shows the outline of whoever is outside.
"""
import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def draw(path):
    """Two prints: what to do before the door opens, in pictures, and a note on a strip of tape."""
    from PIL import Image, ImageDraw, ImageFont
    s = 1024
    im = Image.new("RGB", (2 * s, s + 256), (226, 229, 232))
    d = ImageDraw.Draw(im)
    font = lambda h: ImageFont.truetype("bahnschrift.ttf", h)     # noqa: E731
    ink, grey, red, green, gold = (30, 38, 52), (120, 128, 140), (196, 40, 24), (36, 150, 84), (206, 128, 24)
    d.rectangle((0, 0, 2 * s, 130), fill=(24, 52, 104))
    d.text((46, 65), "Before the door opens", font=font(74), fill=(238, 240, 242), anchor="lm")

    def suit(x, y, k=1.0, side=1, arm=.25):
        q = lambda a, b: (x + a * 300 * k * side, y + b * 300 * k)     # noqa: E731
        box = lambda a, b, c, e, r, col: d.rounded_rectangle((min(q(a, b)[0], q(c, e)[0]), q(a, b)[1], max(q(a, b)[0], q(c, e)[0]), q(c, e)[1]), radius=r * 300 * k, fill=col)     # noqa: E731
        box(-.34, -.62, -.12, -.02, .05, grey)
        box(-.16, -.66, .16, 0, .10, ink)
        for a in (-.14, .02):
            box(a, -.06, a + .12, .52, .04, ink)
        d.line([q(.06, -.52), q(.30, -.52 + arm), q(.48, -.50 + arm * .6)], fill=ink, width=round(34 * k), joint="curve")
        d.ellipse((*q(-.17 if side > 0 else .17, -1.02), *q(.17 if side > 0 else -.17, -.68)), fill=ink)
        box(.0, -.93, .15, -.78, .04, gold)
    for k in range(4):
        x0, y0 = 30 + k % 2 * (s - 8), 160 + k // 2 * 430
        d.rounded_rectangle((x0, y0, x0 + s - 60, y0 + 406), radius=16, fill=(246, 247, 248), outline=grey, width=4)
        d.text((x0 + 30, y0 + 50), str(k + 1), font=font(84), fill=(24, 52, 104), anchor="lm")
    suit(390, 480, .86)
    d.arc((340, 196, 440, 290), 200, 520, fill=green, width=12)
    d.line([(560, 300), (610, 350), (720, 220)], fill=green, width=24, joint="curve")
    suit(s + 320, 480, .86, 1, .02)
    suit(s + 650, 480, .86, -1, .02)
    suit(350, 910, .86, 1, .10)
    d.arc((690, 690, 770, 800), 0, 360, fill=gold, width=20)
    d.line([(390, 800), (470, 860), (600, 830), (712, 790)], fill=gold, width=12, joint="curve")
    d.line([(800, 620), (800, 960)], fill=grey, width=34)
    for x, r, c in ((s + 250, 46, green), (s + 560, 120, red)):
        d.ellipse((x - 130, 660, x + 130, 920), outline=grey, width=14)
        d.ellipse((x - r, 790 - r, x + r, 790 + r), fill=c)
    d.polygon([(s + 405, 765), (s + 430, 790), (s + 405, 815)], fill=ink)
    d.rectangle((s + 760, 650, s + 920, 950), outline=ink, width=16)
    d.polygon([(s + 800, 770), (s + 870, 800), (s + 800, 830)], fill=green)
    d.rectangle((0, s, 2 * s, s + 256), fill=(222, 212, 180))
    d.text((60, s + 128), "left glove: turn it TWICE   - S.", font=ImageFont.truetype("C:/Windows/Fonts/segoepr.ttf", 104), fill=(30, 34, 60), anchor="lm")
    im.save(path, quality=93)


if os.path.basename(sys.argv[0]) == "build_airlock.py" and len(sys.argv) == 2 and sys.argv[1].endswith(".jpg"):
    draw(sys.argv[1])
    sys.exit()

import bmesh  # noqa: E402
import bpy  # noqa: E402

sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
import glass  # noqa: E402
import interior_kit as kit  # noqa: E402
import room_lamps  # noqa: E402
import solid_room  # noqa: E402
from interior_kit import T3, Matrix, Shell, Vector, X, Y, Z, block, box, clip, empty, facing, finish, flat_at, framed, pivot, revolve, rounded, smooth, sweep  # noqa: E402, F401

OUT = os.environ.get("HALLS_OUT", HERE)
PLACES = {1: ((19.2, 45.4, -1), 1), 2: ((-19.2, 45.4, -1), -1), 3: ((28.80, -64, -1), 1), 4: ((-28.80, -64, -1), -1)}     # the middle of the floor in the ship, and which way out is
A, B, H = 2.0, 1.4, 2.5

kit.start()
GOOD = kit.add(kit.material("Air good", (.04, .74, .26), 0, .5, .95))
NONE = kit.add(kit.material("Air none", (1, .045, .012), 0, .5, 1.1))
GREEN = kit.add(kit.material("Green enamel", (.03, .30, .12), 0, .34))
ORANGE = kit.add(kit.material("Safety orange", (.62, .17, .012), 0, .42))
RUBBER = kit.add(kit.material("Capsule skin", (.46, .045, .018), 0, .38))
pic = os.path.join(tempfile.gettempdir(), "common_resolve_airlock.jpg")
subprocess.run(["python", os.path.abspath(__file__), pic], check=True)
PAPER = kit.add(kit.material("Airlock prints", (.5, .5, .5), 0, .7))
kit.picture(PAPER, bpy.data.images.load(pic), "Base Color")
AIR = kit.screen("Air", os.path.join(HERE, "..", "ui", "instruments", "room.png"))
root = kit.new_root("CommonResolveAirlock")
lamps = room_lamps.Lamps(root)
SEC = [(.034, 0, "DARK"), (.034, .046, "GUIDE"), (.034, .056, "DARK"), (.034, .084, "DARK"), (.014, .100, "BLUE"), (.014, .902, "BRONZE"), (.022, .906, "BRONZE"), (.022, .930, "BRONZE"),
       (0, .938, "PALE"), (0, H - .060, "PALE"), (.012, H - .022, "PALE"), (.045, H, "CEIL"), (.10, H, "CEIL")]
S = Shell([(-A, -B), (A, -B), (A, B), (-A, B)], 0, H, SEC, [dict(at=(-A, 0), w=1.30, z0=0, z1=2.25), dict(at=(A, 0), w=1.66, z0=0, z1=2.30)], convex=.12, runner=False, deck="WORKDECK", seams=1.0)
S.build("Room")
S.collide("Room")
wall = lambda x, y, up: S.at(x, y) @ facing((0, 0, up), -Y)     # noqa: E731


def paper(bm, m, w, h, u0, v0, u1, v1, thick=.0008):
    at, lay = flat_at(m @ T3(-w / 2, -h / 2, thick)), bm.loops.layers.uv.verify()
    drawn = bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    f = bm.faces.new([bm.verts.new(at(u * w, v * h, 0)) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))])
    f.material_index, f[drawn] = PAPER, 1
    for l, (u, v) in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        l[lay].uv = u, v


# ================================================================ the way out: a frame that reaches into the ship's passage, and a floor that warns
b = bmesh.new()
F = S.at(A, 0)
kit.frame(b, F, 1.58, 2.245, 0, .062, slot=0, both=False)
for k in range(9):                               # stand clear when the door moves
    x0, y0 = 1.66, -.72 + .16 * k
    q = [(x0, y0), (x0 + .17, y0 + .06), (x0 + .17, y0 + .14), (x0, y0 + .08)]
    kit.loft(b, [[Vector((x, y, z)) for x, y in q] for z in (-.004, .0035)], ORANGE, uv=False)
for x in (.755, 1.60):                            # frames of the hull that hold the room together when it is empty and the ship is not
    for y in (-B, B):
        rounded(b, S.at(x, y) @ T3(0, -.022, 1.245), (.085, .060, 2.44), kit.SHADE, .014, 3)
    rounded(b, T3(x, 0, H - .022), (.085, 2 * B - .02, .060), kit.SHADE, .014, 3)
    for y in (-B, B):
        for z in (1.02, 1.5, 2.0):
            kit.fastener(b, S.at(x, y) @ facing((0, -.052, z), -Y), .011)
finish(b, "Frames")

# ================================================================ the state of the air beside both doors: one whole bar, or three short ones
good, none, b = bmesh.new(), bmesh.new(), bmesh.new()
for x, y in ((A, .975), (A, -.975), (-A, .86), (-A, -.86)):
    m = wall(x, y, 1.22)
    rounded(b, m @ T3(0, 0, .012), (.082, 1.66, .030), kit.SHADE, .012, 3)
    for s in (1, -1):                            # two lips with the dark slot between them
        rounded(b, m @ T3(s * .032, 0, .028), (.012, 1.60, .014), kit.BRONZE, .004)
        rounded(b, m @ T3(0, s * .797, .028), (.066, .012, .014), kit.BRONZE, .004)
    rounded(b, m @ T3(0, 0, .0275), (.050, 1.58, .002), kit.DARK, .0008, 1)
    rounded(good, m @ T3(0, 0, .0315), (.044, 1.57, .005), GOOD, .002, 2)
    for k in (-1, 0, 1):
        rounded(none, m @ T3(0, k * .60, .0315), (.044, .30, .005), NONE, .002, 2)
finish(b, "AirBars")
good, none = finish(good, "Air_Good"), finish(none, "Air_None")
# each bar slides back behind its slot. All four move along X, so the two ends of the room are parts of their own


def split(ob, name):
    out = []
    for s, tag in ((1, "Outer"), (-1, "Inner")):
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().x * s < 0], context="FACES")
        out.append((finish(bm, f"{name}_{tag}", recalc=False), s))
    bpy.data.objects.remove(ob)
    return out


good, none = split(good, "Air_Good"), split(none, "Air_None")
for ob, s in good:
    clip("Airlock_Depressurize", ob, "location", [(1, (0, 0, 0)), (100, (0, 0, 0)), (106, (s * .016, 0, 0)), (120, (s * .016, 0, 0))])
for ob, s in none:
    clip("Airlock_Depressurize", ob, "location", [(1, (s * .016, 0, 0)), (104, (s * .016, 0, 0)), (110, (0, 0, 0)), (120, (0, 0, 0))])

# ================================================================ the gauge: a sealed capsule in a cage. The air in it stays; when the room loses its own, it swells until it fills the cage
G = S.at(1.30, B) @ T3(0, -.215, 1.66)
b = bmesh.new()
R = .190
for k in range(6):                               # the cage: six ribs and two rings
    a = math.pi / 6 * k
    sweep(b, [G @ Vector((R * math.sin(t) * math.cos(a), -R * math.cos(t), R * math.sin(t) * math.sin(a))) for t in kit.np.linspace(-2.45, 2.45, 26)], .0055, kit.BRONZE, 10)
for y, r in ((0, R + .004), (-.13, math.sqrt(R * R - .13 ** 2) + .004)):
    revolve(b, [(r + .008 * math.cos(t), .008 * math.sin(t)) for t in kit.np.linspace(0, math.tau, 12, endpoint=False)], kit.BRONZE, G @ T3(0, y, 0) @ Matrix.Rotation(math.pi / 2, 4, "X"), 48)
W = S.at(1.30, B) @ facing((0, 0, 1.66), -Y)
revolve(b, [(.235, 0), (.235, .012), (.226, .020), (.205, .020), (.198, .014), (.190, .014)], [kit.SHADE, kit.SHADE, kit.BRONZE, kit.BRONZE, kit.PEARL], W, 64, closed=False)
revolve(b, [(.190, .014), (.150, .014)], kit.RED, W, 64, closed=False)            # the marks behind it: red paint at full size, green at rest
revolve(b, [(.150, .014), (.095, .014)], kit.DARK, W, 64, closed=False)
revolve(b, [(.095, .014), (.072, .014)], GREEN, W, 64, closed=False)
revolve(b, [(.072, .014), (.040, .014), (.036, .060), (.022, .066), (0, .066)], [kit.DARK, kit.SHADE, kit.BRONZE, kit.BRONZE], W, 32, closed=False)
sweep(b, [W @ Vector((0, 0, .06)), W @ Vector((0, 0, .15))], .009, kit.BRONZE, 14)
finish(b, "Gauge")
b = bmesh.new()                                  # twelve gores, drawn in where they are sewn
n, rows = 72, []
for t in kit.np.linspace(.10, math.pi - .10, 27):
    rows.append([Vector((math.sin(t) * (1 - .085 * abs(math.cos(6 * a)) ** 6) * math.cos(a), math.cos(t), math.sin(t) * (1 - .085 * abs(math.cos(6 * a)) ** 6) * math.sin(a))) for a in kit.np.linspace(0, math.tau, n, endpoint=False)])
kit.loft(b, rows, RUBBER, uv=False)
for s in (1, -1):
    revolve(b, [(.17, .965), (.17, 1.01), (.13, 1.03), (0, 1.03)], kit.BRONZE, Matrix.Rotation(-s * math.pi / 2, 4, "X"), 28, closed=False)
cap = finish(b, "Gauge_Capsule", root, G.translation, rot=G.to_euler())
small, full = (.082, .070, .082), (.176, .172, .176)
clip("Airlock_Depressurize", cap, "scale", [(1, small), (12, small), (100, full), (120, full)])

# the lever that lets the air out or in, between the same two signs
L = S.at(1.30, B) @ facing((0, 0, 1.16), -Y)
b = bmesh.new()
kit.plate(b, flat_at(L @ T3(-.17, -.17)), .34, .34, kit.PEARL, .012, .030, pull=False)
revolve(b, [(.066, .010), (.066, .030), (.058, .038), (.030, .038)], [kit.SHADE, kit.BRONZE, kit.SHADE], L @ T3(0, -.05, 0), 40, closed=False)
for s, r, c in ((-1, .016, GREEN), (1, .032, kit.RED)):
    q = L @ T3(s * .102, .092, .012)
    revolve(b, [(.042, 0), (.042, .004), (.036, .005)], kit.BRONZE, q, 32, closed=False)
    revolve(b, [(.036, .002), (r, .002)], kit.DARK, q, 32, closed=False)
    revolve(b, [(r, .002), (r * .9, .006), (0, .007)], c, q, 32, closed=False)
for s in (1, -1):                                # a guard, so that no elbow moves it
    sweep(b, smooth([L @ Vector(p) for p in ((s * .150, -.130, .01), (s * .150, -.130, .085), (s * .150, .010, .085), (s * .150, .010, .01))], 5), .007, kit.BRONZE, 12)
finish(b, "PressurePanel")
q = L @ T3(0, -.05, .036)
lever = pivot("Airlock_Lever", q.translation, rot=q.to_euler())
b = bmesh.new()
revolve(b, [(.036, -.002), (.036, .016), (.030, .022), (0, .022)], kit.SHADE, Matrix(), 32, closed=False)
sweep(b, [Vector((0, 0, .012)), Vector((0, .055, .026)), Vector((0, .105, .040))], .010, kit.SHADE, 16)
revolve(b, [(0, -.030), (.014, -.030), (.019, -.024), (.019, .024), (.014, .030), (0, .030)], ORANGE, T3(0, .112, .048) @ Matrix.Rotation(math.pi / 2, 4, "Y"), 24, closed=False)
finish(b, "Airlock_Lever_Mesh", lever)
e = [Matrix.Rotation(a, 4, "Z") for a in (.72, -.72)]
t0, t1 = ((q @ m).to_euler("XYZ") for m in e)
t1.make_compatible(t0)
clip("Airlock_Depressurize", lever, "rotation_euler", [(1, tuple(t0)), (12, tuple(t1)), (120, tuple(t1))])
empty("Interact_Pressure", L.translation + Vector((0, -.80, -1.16)), (0, 1, 0))

# the vent in the ceiling that the air leaves by
b = bmesh.new()
V = T3(1.06, 0, H) @ Matrix.Rotation(math.pi, 4, "X")
revolve(b, [(.215, 0), (.215, .018), (.205, .026), (.172, .026), (.165, .018), (.165, .004), (0, .004)], [kit.SHADE, kit.SHADE, kit.BRONZE, kit.BRONZE, kit.DARK, kit.DARK], V, 64, closed=False)
for k in range(12):
    rounded(b, V @ Matrix.Rotation(math.pi / 6 * k, 4, "Z") @ T3(.118, 0, .013) @ Matrix.Rotation(.5, 4, "X"), (.088, .030, .004), kit.SHADE, .0015, 1)
finish(b, "Vent")
b = bmesh.new()
revolve(b, [(.060, 0), (.156, 0), (.160, .004), (.156, .009), (.05, .013), (0, .013)], [kit.DARK, kit.SHADE, kit.SHADE, kit.PEARL, kit.PEARL], Matrix(), 64, closed=False)
revolve(b, [(.010, 0), (.010, -.07)], kit.BRONZE, Matrix(), 16, closed=False)
plug = finish(b, "Vent_Plug", root, V @ Vector((0, 0, .085)), rot=V.to_euler())
clip("Airlock_Depressurize", plug, "location", [(1, tuple(V @ Vector((0, 0, .085)))), (92, tuple(V @ Vector((0, 0, .085)))), (104, tuple(V @ Vector((0, 0, .0235)))), (120, tuple(V @ Vector((0, 0, .0235))))])

# ================================================================ two suit lockers
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "human_eva.glb"))
new = [o for o in bpy.data.objects if o not in before]
rig = next(o for o in new if o.type == "ARMATURE")
for o in new:
    if o.animation_data:
        o.animation_data.action = None
        for t in o.animation_data.nla_tracks:
            t.mute = t.name != "Visor_Close"
            if not t.mute:
                bpy.context.scene.frame_set(math.ceil(t.strips[0].frame_end))
bpy.context.view_layer.update()
suit = next(o for o in new if o.name.startswith("EvaSuit"))
sun = next(o for o in new if o.name.startswith("SunVisor"))
take = lambda o: bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))     # noqa: E731
visor, vm = take(sun), sun.matrix_world.copy()
for s, k in (("L", 1), ("R", -1)):               # the arms hang down
    p = rig.pose.bones["upper_arm_" + s]
    c = p.matrix.translation.copy()
    p.matrix = Matrix.Translation(c) @ Matrix.Rotation(k * math.radians(27), 4, rig.matrix_world.to_3x3().inverted() @ Y) @ Matrix.Translation(-c) @ p.matrix
bpy.context.view_layer.update()
me = take(suit)
me.transform(suit.matrix_world)
visor.transform(vm)
mats = list(me.materials)
bm = bmesh.new()
bm.from_mesh(me)
n = len(bm.faces)
bm.from_mesh(visor)
bm.faces.ensure_lookup_table()
for f in bm.faces[n:]:
    f.material_index = len(mats)
bm.to_mesh(me)
bm.free()
me.materials.append(visor.materials[0])
me.name = "HangingSuit"
for o in new:
    bpy.data.objects.remove(o)
xs = [v.co.x for v in me.vertices]
print("SUIT", len(me.polygons), "wide", round(min(xs), 3), round(max(xs), 3))
bpy.context.scene.frame_set(1)

WIDE, DEEP, HIGH = 1.06, .62, 2.20


def case(bm):
    """A locker without its doors. Wall frame: X to the right of whoever faces it, -Y towards them."""
    rounded(bm, T3(0, -DEEP / 2 + .02, .045), (WIDE - .04, DEEP - .07, .09), kit.DARK, .006)
    for s in (1, -1):
        rounded(bm, T3(s * (WIDE / 2 - .018), -DEEP / 2, .09 + (HIGH - .09) / 2), (.036, DEEP, HIGH - .09), kit.PEARL, .008, 3)
        rounded(bm, T3(s * (WIDE / 2 - .044), -DEEP + .060, 1.16), (.014, .030, 1.94), kit.LIT, .004)          # light on whoever gets dressed
        sweep(bm, [Vector((s * (WIDE / 2 - .05), -.06, .20)), Vector((s * (WIDE / 2 - .05), -.06, 2.0))], .012, kit.SHADE, 12)
    rounded(bm, T3(0, -DEEP / 2, HIGH - .035), (WIDE - .07, DEEP - .002, .070), kit.BLUE, .010, 3)
    rounded(bm, T3(0, -DEEP / 2, .115), (WIDE - .07, DEEP - .002, .050), kit.SHADE, .010, 3)
    rounded(bm, T3(0, -.018, 1.14), (WIDE - .07, .028, 2.02), kit.DARK, .003)
    o = lambda x, z, w, h, r: rounded(bm, T3(x, -.0348, z), (w, .007, h), kit.PALE, r, 2)     # noqa: E731
    revolve(bm, [(.155, 0), (.155, .0035), (0, .0035)], kit.PALE, facing((0, -.0348, 1.70), -Y), 40, closed=False)          # the outline of whoever is outside
    o(0, 1.22, .44, .60, .003)
    for s in (1, -1):
        o(s * .112, .56, .185, .76, .003)
        rounded(bm, T3(s * .300, -.0348, 1.17) @ Matrix.Rotation(-s * .13, 4, "Y"), (.115, .007, .70), kit.PALE, .003)
    for s in (1, -1):                            # arms that carry the pack, and a tray that holds the boots
        rounded(bm, T3(s * .115, -.055, 1.245), (.050, .070, .11), kit.SHADE, .010)
        sweep(bm, smooth([Vector(p) for p in ((s * .115, -.075, 1.215), (s * .115, -.150, 1.205), (s * .115, -.172, 1.235))], 5), .010, ORANGE, 12)
        rounded(bm, T3(s * .115, -.335, .146), (.175, .40, .012), kit.BRONZE, .004)
        rounded(bm, T3(s * .115, -.15, .175), (.175, .016, .05), kit.BRONZE, .004)
    hose = smooth([Vector(p) for p in ((.455, -.10, 1.62), (.42, -.16, 1.60), (.435, -.20, 1.35), (.455, -.17, 1.0), (.445, -.12, .74), (.44, -.05, .66))], 8)       # air and power while it waits
    sweep(bm, hose, .014, kit.DARK, 14)
    for p in (hose[0], hose[-1]):
        rounded(bm, Matrix.Translation(p), (.05, .05, .06), kit.BRONZE, .010)
    for k in range(3):                           # a shelf for the gloves' liners and the cap
        sweep(bm, [Vector((-.47, -.08 - .05 * k, 2.02)), Vector((.47, -.08 - .05 * k, 2.02))], .006, kit.SHADE, 10)
    rounded(bm, T3(-.25, -.14, 2.055), (.26, .17, .055), kit.CLOTH, .022, 3)
    rounded(bm, T3(.20, -.14, 2.050), (.20, .15, .045), kit.BLANKET, .018, 3)


def door(bm, s, number):
    """A leaf that hangs at the origin and reaches to the middle. A tall window shows from afar whether the suit is there."""
    w, h, t = WIDE / 2 - .006, HIGH - .11, .034
    c, y = -s * (w / 2), -t / 2
    for z, hh in ((.10, .20), (h - .05, .10)):
        rounded(bm, T3(c, y, z), (w, t, hh), kit.PEARL, .008, 3)
    for k in (-1, 1):
        rounded(bm, T3(c + k * (w / 2 - .050), y, h / 2), (.100, t - .0008, h - .002), kit.PEARL, .008, 3)
    rounded(bm, T3(c, y, 1.02), (w - .19, .007, 1.72), kit.GLASS, .002, 1)
    for z in (.205, h - .105):
        rounded(bm, T3(c, y, z), (w - .19, t + .006, .014), kit.BRONZE, .004)
    for k in (-1, 1):
        rounded(bm, T3(c + k * (w / 2 - .105), y, (h + .10) / 2), (.014, t + .006, h - .30), kit.BRONZE, .004)
    gx = -s * (w - .050)                         # a handle for a thick glove
    sweep(bm, smooth([Vector(p) for p in ((gx, -t, .86), (gx, -t - .058, .875), (gx, -t - .060, 1.02), (gx, -t - .058, 1.165), (gx, -t, 1.18))], 6), .012, ORANGE, 16)
    for z in (.25, 1.05, 1.90):
        revolve(bm, [(0, -.05), (.013, -.05), (.013, .05), (0, .05)], kit.BRONZE, T3(0, -t - .004, z), 16, closed=False)
    if s == 1:                                   # at the left hand of whoever faces it
        kit.stencil(bm, facing((c, -t, .105), -Y), number, .105)


bodies = kit.again("LockerCase", case)
for k, x in ((1, -.93), (2, .17)):
    n, F = f"Locker_{k:02d}", S.at(x, -B)
    top = pivot(n, F.translation, rot=F.to_euler())
    kit.place(n + "_Case", bodies, Matrix(), top)
    hang = kit.place(n + "_Suit", me, T3(0, -.375, .155), top)
    hang["states"] = ["there", "gone"]
    block(f"Collision_{n}", T3(0, -DEEP / 2 + .05, HIGH / 2), (WIDE, DEEP - .10, HIGH), top)
    for s, tag in ((1, "P"), (-1, "S")):
        p = pivot(f"{n}_Door_{tag}", (s * (WIDE / 2 - .002), -DEEP - .003, .095), top)
        b = bmesh.new()
        door(b, s, str(k))
        finish(b, p.name + "_Leaf", p)
        block(f"Collision_{p.name}", T3(-s * WIDE / 4, -.02, HIGH / 2), (WIDE / 2, .05, HIGH - .1), p)
        turn = {(1, 1): 3.09, (1, -1): 1.53, (2, 1): 1.53}.get((k, s), 1.72)       # the leaf by the inner door folds right back beside the locker, clear of the doorway; the two in the middle never meet
        clip(n + "_Open", p, "rotation_euler", [(1, (0, 0, 0)), (28, (0, 0, s * turn))])
    empty(f"Stand_{k:02d}", (x, .12, 0), (0, -1, 0))                 # where one puts a suit on: a circle of 1.1 m round it stays free with the doors open
    empty(f"Interact_{n}", (x, -.05, 0), (0, -1, 0))
b = bmesh.new()
paper(b, S.at(.17, -B) @ facing((-.325, -.0335, 1.60), -Y), .235, .030, .01, .01, .99, .19)
finish(b, "Locker_02_Note", recalc=False)

# ================================================================ the other long wall: a bench that folds, tools, and the rail
F = S.at(-1.0, B)
seat = pivot("Bench", (F @ T3(0, -.040, .455)).to_translation(), rot=F.to_euler())
b = bmesh.new()
for k in range(3):
    rounded(b, T3(0, -.075 - .120 * k, 0), (1.56, .108, .034), kit.BLUE, .010, 3)
for s in (1, -1):
    rounded(b, T3(s * .62, -.19, -.030), (.05, .36, .028), kit.SHADE, .006)
    sweep(b, smooth([Vector(p) for p in ((s * .62, -.345, -.035), (s * .62, -.20, -.16), (s * .62, .006, -.33))], 6), .011, kit.BRONZE, 14)
    revolve(b, [(0, -.045), (.017, -.045), (.017, .045), (0, .045)], kit.BRONZE, T3(s * .62, 0, 0) @ Matrix.Rotation(math.pi / 2, 4, "Y"), 20, closed=False)
finish(b, "Bench_Seat", seat)
block("Collision_Bench", T3(0, -.195, 0), (1.56, .36, .06), seat)
r0 = F.to_euler()
r1 = (F.to_3x3() @ Matrix.Rotation(-math.radians(86), 3, "X")).to_euler("XYZ", r0)
clip("Bench_Fold", seat, "rotation_euler", [(1, tuple(r0)), (24, tuple(r1))])
for x in (-1.38, -.62):
    kit.SEATS.append((Vector((x, B - .24, 0)), Vector((0, -1, 0)), None))

b = bmesh.new()
rounded(b, wall(-1.0, B, 1.60) @ T3(0, 0, .006), (1.16, .62, .012), kit.SHADE, .005)
paper(b, wall(-1.0, B, 1.60), 1.12, .56, 0, .2, 1, 1, .0155)
for s in (1, -1):
    rounded(b, wall(-1.0, B, 1.60) @ T3(0, s * .292, .012), (1.16, .022, .016), kit.BRONZE, .004)
    rounded(b, wall(-1.0, B, 1.60) @ T3(s * .571, 0, .012), (.022, .60, .016), kit.BRONZE, .004)

T = wall(.14, B, 1.42)
kit.plate(b, flat_at(T @ T3(-.27, -.36)), .54, .72, kit.DARK, .010, .030, pull=False)


def clamp(x, y, w=.05):
    for s in (1, -1):
        rounded(b, T @ T3(x + s * w / 2, y, .028), (.010, .034, .040), kit.BRONZE, .003)
    rounded(b, T @ T3(x, y, .012), (w + .02, .040, .010), kit.BRONZE, .003)


up = lambda x, y, z: T @ T3(x, y, z) @ Matrix.Rotation(-math.pi / 2, 4, "X")     # noqa: E731  Z of the turned part points up the wall
# a driver with a long grip, a bar to pry with, a lamp, and patches for a hole in the hull
revolve(b, [(0, -.17), (.020, -.17), (.024, -.16), (.024, -.05), (.020, -.04), (.020, .03), (.034, .05), (.036, .12), (.030, .14), (.014, .15), (.010, .20), (.010, .24), (0, .24)],
        [ORANGE, ORANGE, kit.EDGE, ORANGE, kit.SHADE, kit.SHADE, kit.PEARL, kit.PEARL, kit.SHADE, kit.SHADE, kit.SHADE, kit.SHADE], up(-.19, .06, .046), 28, closed=False)
clamp(-.19, -.06)
clamp(-.19, .075, .078)
sweep(b, smooth([T @ Vector(p) for p in ((-.075, -.27, .050), (-.075, -.20, .040), (-.075, .18, .040), (-.060, .245, .040), (-.030, .262, .040), (-.012, .235, .046))], 6), .0115, kit.SHADE, 16)
sweep(b, [T @ Vector((-.075, -.16, .040)), T @ Vector((-.075, .02, .040))], .0155, ORANGE, 18)
clamp(-.075, -.21, .034)
clamp(-.075, .12, .034)
revolve(b, [(0, -.11), (.022, -.11), (.024, -.10), (.024, .03), (.040, .07), (.042, .11), (.038, .115), (.036, .108)], [kit.EDGE, kit.EDGE, kit.EDGE, ORANGE, ORANGE, kit.BRONZE, kit.BRONZE], up(.06, .15, .052), 32, closed=False)
revolve(b, [(.036, .108), (0, .108)], kit.PALE, up(.06, .15, .052), 32, closed=False)
clamp(.06, .10, .054)
for k, r in enumerate((.085, .064, .045)):
    q = T @ T3((.165, .172, .18)[k], (.20, .015, -.125)[k], .012)
    revolve(b, [(r, 0), (r, .012), (r - .006, .016), (r * .62, .018), (r * .60, .022), (0, .022)], [kit.BRONZE, kit.BRONZE, kit.PEARL, ORANGE, ORANGE], q, 40, closed=False)
rounded(b, T @ T3(.06, -.265, .050), (.30, .13, .080), kit.BLUE, .022, 3)          # sealant and spare seals
rounded(b, T @ T3(.06, -.225, .092), (.20, .014, .010), ORANGE, .004)
kit.pull(b, T @ T3(.06, -.285, .089), .12)
S.handrail(b, [(.14, B, .68), (1.30, B, .74), (-.38, -B, 2.35), (A, 1.15, .8), (A, -1.15, .8), (-A, 1.0, .9), (-A, -1.0, .9), (1.07, -B, .72)])
kit.locker(b, S.at(1.07, -B))
kit.battery(b, wall(-1.0, B, 2.10))
for y in (-.20, .20):                            # rails on the ceiling, for hands and for boots when nothing has weight
    sweep(b, smooth([Vector(p) for p in ((-1.55, y, H - .004), (-1.55, y, H - .075), (-1.50, y, H - .085), (.25, y, H - .085), (.30, y, H - .075), (.30, y, H - .004))], 5), .014, kit.EDGE, 16)
    for q in (-1.55, .30):
        revolve(b, [(.032, 0), (.032, .006), (.026, .010), (.014, .010)], kit.BRONZE, T3(q, y, H) @ Matrix.Rotation(math.pi, 4, "X"), 24, closed=False)
finish(b, "Fittings")

# tethers at the outer door: an eye in the hull, a reel under it, and the hook parked in the eye
for k, y in enumerate((-1.168, 1.168), 1):
    b, q = bmesh.new(), wall(A, y, 1.20)
    rounded(b, q @ T3(0, .16, .008), (.150, .190, .018), kit.SHADE, .007, 3)
    for s in (1, -1):
        for t in (1, -1):
            kit.fastener(b, q @ T3(s * .055, .16 + t * .075, .016), .009)
    eye = [q @ Vector((.045 * math.cos(a), .165 + .045 * math.sin(a), .016 + .050)) for a in kit.np.linspace(0, math.tau, 28)]
    sweep(b, eye, .0095, ORANGE, 14)
    sweep(b, [q @ Vector((0, .210, .016)), q @ Vector((0, .210, .050))], .016, ORANGE, 16)
    revolve(b, [(0, .010), (.088, .010), (.094, .018), (.094, .030), (.080, .034), (.080, .070), (.094, .074), (.094, .086), (.088, .094), (.030, .094), (.026, .100), (0, .100)],
            [kit.SHADE] * 3 + [kit.BLUE, kit.BLUE, kit.BLUE] + [kit.SHADE] * 3 + [kit.BRONZE] * 2, q @ T3(0, -.14, 0), 48, closed=False)
    hook = smooth([q @ Vector(p) for p in ((.0, .005, .060), (-.026, .030, .060), (-.026, .110, .060), (-.008, .134, .060), (.022, .122, .060), (.028, .090, .060), (.026, .035, .060), (.004, .006, .060))], 6)
    sweep(b, hook, .0070, kit.BRONZE, 12)
    sweep(b, smooth([q @ Vector(p) for p in ((.0, .004, .060), (.002, -.02, .060), (.062, -.060, .056), (.082, -.11, .052))], 7), .0075, ORANGE, 12)
    finish(b, f"Tether_{k:02d}")
    empty(f"Tether_Hook_{k:02d}", q @ Vector((0, .165, .066)), (-1, 0, 0))
b = bmesh.new()                                  # a pane that says the same in numbers, for who wants them
q = wall(-A, 1.10, 1.50)
rounded(b, q @ T3(0, 0, .010), (.336, .276, .024), kit.SHADE, .008, 3)
w, h = .300, .240
loops = [kit.ring_of(flat_at(q @ T3(-w / 2, -h / 2, .0215)), 0, w, 0, h, g, l, .008, m=1) for g, l in ((.007, 0), (.007, .004), (.001, .005), (0, .002))]
kit.loft(b, loops, kit.BRONZE, cap=False)
at, lay, drawn = flat_at(q @ T3(-w / 2, -h / 2, .0235)), b.loops.layers.uv.verify(), b.faces.layers.int.get("drawn") or b.faces.layers.int.new("drawn")
f = b.faces.new([b.verts.new(at(u * w, v * h, 0)) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))])
f.material_index, f[drawn] = AIR, 1
for l, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
    l[lay].uv = uv
finish(b, "AirPane", recalc=False)

b = bmesh.new()                                  # two lights along the room, out of the way of a helmet
for y in (-.66, .66):
    rounded(b, T3(-.02, y, H - .016), (3.34, .190, .050), kit.SHADE, .016, 3)
    for s in (1, -1):
        rounded(b, T3(-.02, y + s * .066, H - .044), (3.24, .014, .012), kit.BRONZE, .004)
    for x in (-1.10, -.02, 1.06):
        rounded(b, T3(x, y, H - .0425), (1.04, .112, .006), kit.LIT, .002)
finish(b, "CeilingLights")

for n, (p, s) in PLACES.items():
    M = (Matrix.Translation(p) @ Matrix.Rotation(0 if s > 0 else math.pi, 4, "Z")).inverted()
    empty(f"Ship_Origin_{n:02d}", M.translation, M.to_3x3() @ -Y)
kit.tidy(root)
solid_room.close(root, also=[(x, y, z) for x in (-1.6, -.5, .7, 1.6) for y in (-.3, .5) for z in (.9, 1.7, 2.2)])
glass.part(root, {"AirPane": "Air!"}, lambda u, v: "room", "Display Air")
cabin = [p for p in room_lamps.glowing("CeilingLights", "Cabin light") if p.area > .05]
lamps.add("Room", cabin, float(os.environ.get("WATTS", 150)), alert="dim", toward=-Z)
kit.strips(lamps, "Room_Walls", "Floor", "Guide light", 20, 10, color=(.45, .65, 1))
for n in ("Locker_01", "Locker_02"):
    for p in [p for p in room_lamps.glowing(n + "_Case", "Cabin light") if p.area > .02][:2]:
        lamps.add("Locker", p, 5, toward=Vector((0, -.8, 0)) + Vector((-.6 if p.middle[0] > (-.93 if n == "Locker_01" else .17) else .6, 0, 0)), alert="dim", parent=bpy.data.objects[n], cone=150)
for tag, col, normal in (("Good", (.25, 1, .55), "on"), ("None", (1, .16, .08), "off")):
    for end in ("Outer", "Inner"):
        n0, ob = len(lamps.made), f"Air_{tag}_{end}"
        ps = [q for q in room_lamps.glowing(ob, "Air " + tag.lower()) if q.area > .005]
        for s in (1, -1):
            side = [q for q in ps if q.middle[1] * s > 0]
            lamps.add(f"Air_{tag}", room_lamps.joined(side), 3.2, color=col, toward=Vector((-1 if end == "Outer" else 1, 0, 0)), lift=.05, normal=normal, power_loss="same" if tag == "Good" else "off")
        for lamp, _ in lamps.made[n0:]:
            lamp["shows_with"] = ob
ready = [p for p in room_lamps.glowing("Fittings", "Emergency light") if p.area > .004]
lamps.add("Emergency", ready, 22 * len(ready), color=(.70, .84, 1), normal="off", alert="off", power_loss="on")
kit.seats()
lamps.report()
kit.export(root, os.path.join(OUT, "common_resolve_airlock.glb"))
