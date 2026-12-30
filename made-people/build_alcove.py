"""Builds the rest-and-repair alcove: 1.2 m wide, 0.62 m deep, 2.16 m tall, standing against or set into any corridor wall.

    python ..\\tools\\run_blender.py build_alcove.py
A Tender docks standing on the left (Stand_01). On the right a Likewise sits (Seat_01), or the seat folds away and a small
Tender rolls in (Stand_02). Occupants face -Y, out of the alcove. Writes alcove.glb. The floor is z = 0, the back y = 0.31.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

W, F, B, H = .60, -.31, .31, 2.16
SEAT_Z, SEAT_FRONT = .45, -.16
reset()
material("Tender enamel", (.62, .58, .50), .15, .45), material("Graphite", (.040, .043, .048), .35, .5), material("Steel", (.42, .43, .44), .95, .32)
material("Tender light", MINT, 0, .4, 1.1), material("Lamp", (1.0, .72, .42), 0, .5, 2.0), material("Sand cloth", (.36, .27, .18), 0, .85)
material("Inner panel", (.30, .31, .31), .2, .5), material("Turquoise part", (.055, .34, .33), .2, .45), material("Marigold part", (.72, .32, .040), .2, .45)
material("Coral part", (.62, .13, .085), .2, .45), material("Blue part", (.030, .085, .24), .2, .45), material("Moss part", (.13, .22, .055), .2, .45)
E, G, ST, L, IN, CL = "Tender enamel", "Graphite", "Steel", "Tender light", "Inner panel", "Sand cloth"
root = bpy.data.objects.new("Alcove", None)
bpy.context.collection.objects.link(root)
objs = []


def rounded(points, radius, seg=5):
    """2D outline with its corners rounded."""
    out, n = [], len(points)
    for i, p in enumerate(points):
        p, a, b = Vector(p), Vector(points[i - 1]), Vector(points[(i + 1) % n])
        r = min(radius, (a - p).length * .48, (b - p).length * .48)
        s, e = p + (a - p).normalized() * r, p + (b - p).normalized() * r
        out += [(s * (1 - u) ** 2 + p * 2 * u * (1 - u) + e * u * u) for u in (k / seg for k in range(seg + 1))]
    return out


def slab(m, outline, x0, x1, mat, radius=.05, soft=.008, bones="s"):
    """A panel with this side outline (y, z), from x0 to x1, edges softened."""
    line = rounded(outline, radius)
    c = sum(line, Vector((0, 0))) / len(line)
    n = len(line)
    inner = []
    for i, p in enumerate(line):
        t = (line[(i + 1) % n] - line[i - 1]).normalized()
        q = Vector((-t.y, t.x))
        inner.append(p + q * soft * (1 if area2(line) > 0 else -1))
    m.loops([[Vector((x, p.x, p.y)) for p in ring] for x, ring in ((x0, inner), (x0 + soft, line), (x1 - soft, line), (x1, inner))], mat, bones)


def area2(p):
    return sum(p[i].x * p[(i + 1) % len(p)].y - p[(i + 1) % len(p)].x * p[i].y for i in range(len(p)))


def part(m, name, pivot=(0, 0, 0), parent=None):
    ob = m.mesh(name)
    pivot = Vector(pivot)
    ob.data.transform(Matrix.Translation(-pivot))
    ob.parent = parent or root
    base = Vector(parent["pivot"]) if parent else Vector()
    ob["pivot"] = pivot
    ob.location = pivot - base
    select(ob)
    bpy.ops.object.material_slot_remove_unused()
    objs.append(ob)
    return ob


# ---------------------------------------------------------------- frame
m = Model()
cheek = [(B, 0), (F + .02, 0), (F + .02, .12), (.17, .34), (.17, 1.34), (F + .06, 1.72), (F, 1.90), (F + .02, H), (B, H)]
for sx in (-1, 1):
    x = sorted((sx * W, sx * (W - .036)))
    slab(m, cheek, *x, E, .09, .010)
    x = sorted((sx * (W - .036), sx * (W - .042)))
    slab(m, [(B - .03, .05), (F + .07, .05), (F + .07, .085), (.205, .33), (.205, 1.35), (F + .11, 1.70), (F + .11, 1.80), (B - .03, 1.80)], *x, IN, .07, .002)
m.rbox((0, B - .015, H / 2), (2 * W - .06, .030, H - .02), E, "s", .006)
m.rbox((0, (F + B) / 2 + .01, 2.035), (2 * W - .05, B - F - .03, .225), E, "s", .045, seg=4)      # head box
m.rbox((0, F + .055, 1.917), (2 * W - .16, .060, .016), G, "s", .005)
m.rbox((0, F + .055, 1.909), (2 * W - .20, .038, .008), "Lamp", "s", .002)
m.rbox((0, .13, 1.917), (2 * W - .16, .060, .016), G, "s", .005)
m.rbox((0, .13, 1.909), (2 * W - .20, .038, .008), "Lamp", "s", .002)
m.rbox((0, F + .012, 2.045), (.34, .012, .060), G, "s", .006)                 # status strip: one light for each place
for i, x in enumerate((-.10, 0, .10)):
    m.rbox((x, F + .006, 2.045), (.070, .010, .022), L, "s", .004)
for x in (-.40, .40):                                                       # ribbed heat vents, never flat grids
    for i in range(5):
        m.rbox((x, F + .008, 1.985 + i * .028), (.200, .016, .011), G, "s", .004)
m.rbox((0, .278, .50), (.022, .036, .86), G, "s", .006)                       # cable spine between the two places
m.rbox((0, .278, 1.42), (.022, .036, .86), G, "s", .006)
m.rbox((-.295, -.02, .004), (.50, .54, .008), G, "s", .003)                   # standing plate
for sx in (-1, 1):
    m.rbox((-.295 + sx * .102, .060, .009), (.110, .225, .006), IN, "s", .002)
    m.rbox((-.295 + sx * .102, -.075, .0095), (.100, .014, .006), L, "s", .002)
m.rbox((.300, -.02, .003), (.52, .54, .006), G, "s", .002)
for x in (.122, .478):                                                      # guide lines for small wheels
    m.rbox((x, -.02, .0055), (.012, .50, .004), "Marigold part", "s", .001)

# left: the Tender's dock, at the height of the socket in its back
LATCH = 1.158
m.rbox((-.295, .268, LATCH), (.300, .034, .520), IN, "s", .016, seg=3)
m.rbox((-.295, .254, LATCH), (.185, .018, .185), G, "s", .008)
m.puck((-.295, .247, LATCH), Y, .058, .016, ST, "s", .004)
m.puck((-.295, .243, LATCH), Y, .034, .020, L, "s", .003)
m.rbox((-.295, .270, .835), (.220, .030, .050), CL, "s", .012, seg=3)          # rest for the hips
m.rbox((-.295, .270, 1.52), (.230, .040, .150), CL, "s", .018, seg=3)          # and the head
for i in range(7):
    m.rbox((-.295, .276, .32 + i * .045), (.300, .024, .020), G, "s", .007)

# right: the back and head cushion for a seated Likewise
m.rbox((.300, .262, .80), (.400, .046, .500), CL, "s", .022, seg=4)
m.rbox((.300, .2465, .80), (.150, .018, .300), IN, "s", .008)
m.rbox((.300, .238, .80), (.022, .006, .240), L, "s", .002)
m.rbox((.300, .262, 1.205), (.260, .050, .160), CL, "s", .022, seg=4)
for sx in (-1, 1):
    m.rbox((.300 + sx * .205, .245, SEAT_Z - .022), (.030, .090, .080), G, "s", .008)
# small dock for a little one, seen when the seat is up
m.puck((.300, .284, .275), Y, .040, .020, G, "s", .004)
m.puck((.300, .276, .275), Y, .021, .014, L, "s", .003)

# open shelf over the seat: borrowed things worth keeping
SH0, SH1 = 1.690, 1.905
m.rbox((.300, .195, SH0), (.540, .200, .018), E, "s", .005)
m.rbox((.300, .103, SH0 + .022), (.540, .010, .028), ST, "s", .004)
for i, c in enumerate(("Turquoise part", "Coral part", "Moss part", "Marigold part", "Blue part")):       # name plates of ships served on
    m.rbox((.085 + i * .050, .262, SH0 + .074 + (i % 2) * .006), (.041, .010, .100 + (i % 2) * .012), c, "s", .005, Matrix.Rotation(math.radians(-7), 4, "X"))
m.tube((.480, .190, SH0 + .009), Z, [(0, .030, .030), (.004, .034, .034), (.078, .036, .036), (.080, .033, .033), (.012, .029, .029)], "Turquoise part", "s", sides=28, per=1)
m.hose([(.513, .190, SH0 + .070), (.540, .190, SH0 + .064), (.540, .190, SH0 + .034), (.512, .190, SH0 + .028)], .0050, "Turquoise part", "s", sides=10)
m.tube((.385, .185, SH0 + .008), Z, [(0, .028, .028), (.012, .028, .028), (.020, .012, .012), (.040, .010, .010)], G, "s", sides=20, per=1)          # a spare hand on its stand
m.rbox((.385, .185, SH0 + .066), (.060, .026, .046), E, "s", .010, seg=3)
for i in range(3):
    m.tube((.365 + i * .020, .185, SH0 + .086), Vector(((i - 1) * .07, 0, 1)), [(0, .0085, .0085), (.040, .0085, .0080), (.052, .0040, .0040)], G, "s", sides=12)
m.tube((.352, .180, SH0 + .056), Vector((-.9, 0, .8)), [(0, .0090, .0090), (.030, .0080, .0080), (.040, .0040, .0040)], G, "s", sides=12)
# drawer housing under the shelf
m.rbox((.300, .200, 1.683), (.540, .190, .012), E, "s", .003)
m.rbox((.300, .200, 1.515), (.540, .190, .014), E, "s", .004)
for x in (.034, .300, .566):
    m.rbox((x, .200, 1.60), (.014, .190, .172), E, "s", .004)
m.rbox((.300, .290, 1.60), (.530, .012, .165), G, "s", .003)

# control panel and grab rail on the front edges
m.rbox((.571, .150, 1.205), (.052, .046, .190), G, "s", .010, seg=3)
m.rbox((.571, .124, 1.245), (.036, .006, .080), L, "s", .003)
for i, c in enumerate(("Marigold part", "Coral part")):
    m.puck((.571, .124, 1.170 - i * .036), Y, .0125, .012, c, "s", .002, sides=20)
for x in (-.585,):
    m.hose([(x, .180, .70), (x, .125, .715), (x, .120, .76), (x, .120, 1.10), (x, .125, 1.145), (x, .180, 1.16)], .0125, "Marigold part", "s", per=5, sides=14)
# rail for the service arm
RY = -.135
m.rbox((-.02, RY, 1.915), (1.02, .050, .022), ST, "s", .005)
frame = part(m, "Alcove_Frame")

# ---------------------------------------------------------------- moving parts
m = Model()
m.rbox((.300, (SEAT_FRONT + .215) / 2, SEAT_Z - .030), (.400, .215 - SEAT_FRONT, .026), E, "s", .010, seg=3)
m.rbox((.300, (SEAT_FRONT + .205) / 2, SEAT_Z - .010), (.384, .195 - SEAT_FRONT, .030), CL, "s", .013, seg=4)
for sx in (-1, 1):
    m.puck((.300 + sx * .180, .222, SEAT_Z - .030), X, .017, .034, G, "s", .003, sides=20)
seat = part(m, "Seat", (.300, .222, SEAT_Z - .030))

drawers = []
for i, x in enumerate((.167, .433)):
    m = Model()
    y0, y1, z0, z1 = .104, .276, 1.528, 1.672
    m.rbox((x, y0, (z0 + z1) / 2), (.246, .014, z1 - z0), "Inner panel" if i else E, "s", .005)
    m.rbox((x, (y0 + y1) / 2, z0 + .008), (.226, y1 - y0, .008), G, "s", .002)
    for sx in (-1, 1):
        m.rbox((x + sx * .111, (y0 + y1) / 2, z0 + .050), (.006, y1 - y0, .092), G, "s", .002)
    m.rbox((x, y1 - .003, z0 + .050), (.226, .006, .092), G, "s", .002)
    m.hose([(x - .050, y0 - .004, z0 + .096), (x - .046, y0 - .022, z0 + .096), (x + .046, y0 - .022, z0 + .096), (x + .050, y0 - .004, z0 + .096)], .0055, ST, "s", per=4, sides=10)
    for k in range(3):                           # sorted parts: joint cores, plates, lights
        for j in range(2):
            p = Vector((x - .072 + k * .072, y0 + .055 + j * .070, z0 + .040))
            if (k + i) % 3 == 0:
                m.puck(p, Z, .022, .044, G, "s", .004, sides=18)
                m.puck(p + Z * .022, Z, .010, .010, ST, "s", .002, sides=14)
            elif (k + i) % 3 == 1:
                m.rbox(p, (.046, .036, .052), ("Coral part", "Turquoise part")[j], "s", .010, seg=3)
            else:
                m.puck(p, Z, .018, .046, L, "s", .004, sides=18)
    drawers.append(part(m, f"Drawer_{i + 1:02d}", (x, y0, z0)))

# service arm: a carriage on the rail, two links and a soft-tipped tool head, folded flat over the Tender's place
C0 = Vector((-.500, RY, 1.880))
J1, J2, J3 = C0 + Vector((0, 0, -.035)), C0 + Vector((.360, 0, -.035)), C0 + Vector((.060, 0, -.062))
m = Model()
m.rbox(C0 + Vector((0, 0, .016)), (.090, .074, .030), G, "s", .007, seg=3)
m.puck(C0 + Vector((0, 0, -.010)), Z, .026, .030, ST, "s", .004)
m.puck(J1, Y, .026, .060, G, "s", .005)
car = part(m, "ServiceArm_Carriage", C0)
m = Model()
for sy in (-1, 1):
    m.rbox((J1 + J2) / 2 + Y * sy * .024, ((J2 - J1).length + .030, .010, .030), E, "s", .005)
m.puck(J2, Y, .021, .056, G, "s", .004)
l1 = part(m, "ServiceArm_Upper", J1, car)
m = Model()
m.tube(J2, J3 - J2, [(.010, .013, .013), (.022, .0165, .0165), ((J3 - J2).length - .02, .0145, .0145), ((J3 - J2).length, .011, .011)], "Marigold part", "s", sides=20)
m.puck(J3, Y, .018, .040, G, "s", .004)
l2 = part(m, "ServiceArm_Fore", J2, l1)
m = Model()
d = Vector((-1, 0, 0))
m.tube(J3, d, [(0, .012, .012), (.012, .021, .021), (.040, .023, .023), (.050, .017, .017)], E, "s", sides=24)
m.puck(J3 + d * .051, d, .0165, .010, L, "s", .003, sides=24)
for k in range(3):
    a = 2 * math.pi * k / 3
    q = Vector((0, math.cos(a), math.sin(a)))
    m.hose([J3 + d * .040 + q * .017, J3 + d * .060 + q * .024, J3 + d * .082 + q * .015], .0042, G, "s", per=4, sides=10)
l3 = part(m, "ServiceArm_Tool", J3, l2)

# ---------------------------------------------------------------- clips, one mechanism each, closed at frame 1
AXY, AXX = Vector((0, 1, 0)), Vector((1, 0, 0))


def mech(name, moves, frames):
    """moves: (object, [(share of time, shift, axis, degrees)]). Every object gets its own strip under one clip name."""
    for ob, keys in moves:
        ob.rotation_mode = "QUATERNION"
        base = Vector(ob.location)
        ob.animation_data_create()
        ob.animation_data.action = bpy.data.actions.new(f"{name}_{ob.name}")
        for u, shift, axis, deg in keys:
            f = 1 + round(u * frames)
            ob.location = base + Vector(shift)
            ob.rotation_quaternion = Quaternion(axis, math.radians(deg))
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("rotation_quaternion", frame=f)
        track(ob, name)
        ob.location, ob.rotation_quaternion = base, (1, 0, 0, 0)


O = (0, 0, 0)
mech("Seat_Fold", [(seat, [(0, O, AXX, 0), (1, O, AXX, -87)])], 36)
for i, ob in enumerate(drawers):
    mech(f"Drawer_{i + 1:02d}_Open", [(ob, [(0, O, AXX, 0), (1, (0, -.165, 0), AXX, 0)])], 24)
mech("ServiceArm_Extend", [(car, [(0, O, AXY, 0), (.40, (.510, 0, 0), AXY, 0), (1, (.510, 0, 0), AXY, 0)]), (l1, [(0, O, AXY, 0), (.35, O, AXY, 0), (1, O, AXY, 97)]),
                           (l2, [(0, O, AXY, 0), (.35, O, AXY, 0), (.68, O, AXY, -88), (1, O, AXY, -172)]), (l3, [(0, O, AXY, 0), (.5, O, AXY, 0), (1, O, AXY, 32)])], 75)

nodes = [node("Stand_01", (-.295, .096, .012), parent=root), node("Seat_01", (.300, SEAT_FRONT - .127, 0), parent=root), node("Stand_02", (.300, -.035, .007), parent=root),
         node("Interact_01", (.571, .118, 1.205), parent=root), node("Charge_01", (-.295, .233, LATCH), parent=root), node("Charge_02", (.300, .270, .275), parent=root)]
cols = [cbox("Collision_Back", (1.2, .05, H), (0, .285, H / 2), root), cbox("Collision_Top", (1.2, .62, .26), (0, 0, 2.03), root),
        cbox("Collision_Cheek_L", (.042, .14, H), (.579, .24, H / 2), root), cbox("Collision_Cheek_R", (.042, .14, H), (-.579, .24, H / 2), root),
        cbox("Collision_Foot_L", (.042, .46, .16), (.579, -.06, .08), root), cbox("Collision_Foot_R", (.042, .46, .16), (-.579, -.06, .08), root), cbox("Collision_Shelf", (.55, .20, .40), (.300, .20, 1.71), root)]
sc = cbox("Collision_Seat", (.40, .375, .05), (0, 0, 0))
sc.parent, sc.location = seat, (0, -.195, .010)
cols.append(sc)
low = min((o.matrix_world @ v.co).x for o in objs for v in o.data.vertices), max((o.matrix_world @ v.co).x for o in objs for v in o.data.vertices)
print("BUILD width", low)
export(os.path.join(HERE, "alcove.glb"), [root, *objs, *nodes, *cols], True)
