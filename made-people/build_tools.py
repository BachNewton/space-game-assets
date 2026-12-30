"""Builds the two tools the made peoples designed for themselves.

    python ..\\tools\\run_blender.py build_tools.py
fitall.glb: the Tenders' driver, with five heads for the fasteners of five shipyards. Clip Head_Change turns to the next head.
seam_light.glb: the Likewise's mender, which closes fine seams in skin, cloth or hull film with warm light. Clip Shade_Open.
Origin at the main grip, forward -Y, up +Z.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

AXX = Vector((1, 0, 0))


def start(name):
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    return root


def part(m, name, root, pivot=(0, 0, 0)):
    ob = m.mesh(name)
    ob.data.transform(Matrix.Translation(-Vector(pivot)))
    ob.parent, ob.location = root, pivot
    select(ob)
    bpy.ops.object.material_slot_remove_unused()
    return ob


def turn(ob, name, frames, deg, shift=(0, 0, 0)):
    ob.rotation_mode = "QUATERNION"
    base = Vector(ob.location)
    ob.animation_data_create()
    ob.animation_data.action = bpy.data.actions.new(name)
    for f, u in ((1, 0), (frames, 1)):
        ob.rotation_quaternion, ob.location = Quaternion(AXX, math.radians(deg * u)), base + Vector(shift) * u
        ob.keyframe_insert("rotation_quaternion", frame=f)
        ob.keyframe_insert("location", frame=f)
    track(ob, name)
    ob.rotation_quaternion, ob.location = (1, 0, 0, 0), base


E, G, ST, L, S = "Tender enamel", "Graphite", "Steel", "Tender light", "s"
# ---------------------------------------------------------------- Fitall
reset()
material(E, (.62, .58, .50), .15, .45), material(G, (.040, .043, .048), .35, .5), material(ST, (.42, .43, .44), .95, .32), material(L, MINT, 0, .4, 1.1)
material("Turquoise part", (.055, .34, .33), .2, .45), material("Marigold part", (.72, .32, .040), .2, .45), material("Coral part", (.62, .13, .085), .2, .45)
m, root = Model(), start("Fitall")
tilt = Vector((0, .20, -1)).normalized()
top = Vector((0, -.004, .044))
m.tube(top, tilt, [(0, .017, .0135), (.010, .0185, .0145), (.050, .0175, .0140), (.088, .0185, .0145), (.100, .0190, .0150)], G, S, wide=Y, sides=28, per=3)
for i in range(4):
    m.ring(top + tilt * (.026 + i * .018), tilt, .0182, .0016, G, S, squash=.78, sides=24, rnd=6) if False else None
m.tube(top + tilt * .100, tilt, [(0, .0205, .0165), (.004, .0225, .0185), (.026, .0225, .0185), (.031, .0190, .0150)], "Marigold part", S, wide=Y, sides=28, per=1)      # power cell
m.rbox(top + tilt * .116 + Vector((0, -.0225, 0)), (.010, .004, .012), L, S, .0015)
z = .064
m.tube((0, .052, z), -Y, [(0, .014, .014), (.004, .021, .021), (.020, .0245, .0245), (.080, .0245, .0235), (.110, .0215, .0205), (.118, .017, .017)], E, S, wide=Z, sides=32, per=2)       # motor
for i in range(4):
    m.ring((0, .038 - i * .008, z), Y, .0236, .0018, G, S, sides=28, rnd=6)
m.rbox((0, -.022, z + .0235), (.014, .040, .006), L, S, .002)                                         # charge light on top
m.hose([(0, -.022, .034), (0, -.036, .018), (0, -.039, -.004), (0, -.030, -.024), (0, .002, -.030)], .0036, ST, S, per=5, sides=10)         # guard
m.rbox((0, -.0235, .022), (.010, .009, .024), "Coral part", S, .0035, seg=3)                          # trigger
hub = Vector((0, -.098, z))
for sx in (-1, 1):                                # fork that holds the turret
    m.rbox((sx * .0215, -.080, z), (.006, .058, .026), E, S, .0028, seg=3)
    m.puck((sx * .0255, hub.y, z), X, .0105, .005, ST, S, .0015, sides=20)
m.ring((0, .056, z + .002), X, .010, .0025, ST, S, sides=20)                                          # hanging ring
body = part(m, "Fitall_Body", root)
m = Model()
m.puck(hub, X, .021, .034, G, S, .004, sides=30)
for i in range(5):                                # five heads: hex, square, slot, tube, magnet
    a = math.radians(72 * i)
    d = Vector((0, -math.cos(a), math.sin(a)))
    c = hub + d * .019
    m.tube(c, d, [(0, .0085, .0085), (.008, .0085, .0085), (.010, .0065, .0065)], ("Turquoise part", "Marigold part", "Coral part", E, G)[i], S, wide=X, sides=16, per=1)
    if i == 0:
        m.tube(c + d * .008, d, [(0, .0048, .0048), (.026, .0048, .0048)], ST, S, wide=X, sides=6, per=1)
    elif i == 1:
        m.rbox(c + d * .017, (.0068, .0068, .020), ST, S, .0008, d.to_track_quat("Z", "X").to_matrix().to_4x4())
    elif i == 2:
        m.rbox(c + d * .017, (.0120, .0030, .020), ST, S, .0007, d.to_track_quat("Z", "X").to_matrix().to_4x4())
    elif i == 3:
        m.tube(c + d * .008, d, [(0, .0062, .0062), (.016, .0062, .0062), (.016, .0040, .0040), (.006, .0040, .0040)], ST, S, wide=X, sides=18, per=1)
    else:
        m.puck(c + d * .014, d, .0078, .010, ST, S, .0015, sides=20)
turret = part(m, "Fitall_Heads", root, hub)
turn(turret, "Head_Change", 18, 72)
ex = [node("Grip_Main", (0, 0, 0), parent=root), node("Tip", hub + Vector((0, -.053, 0)), parent=root), node("Holster", (0, .062, z), parent=root), cbox("Collision_Fitall", (.052, .215, .155), (0, -.045, .012), root)]
export(os.path.join(HERE, "fitall.glb"), [root, body, turret, *ex], True)

# ---------------------------------------------------------------- Seam light
reset()
material("Mist enamel", (.30, .42, .48), .2, .42), material("Sand grip", (.56, .49, .39), 0, .8), material("Champagne", (.66, .55, .40), .92, .3), material(L, MINT, 0, .4, 1.3)
material(G, (.040, .043, .048), .35, .5), material("Clear shade", (.70, .90, .84), 0, .08, 0, .42)
m, root = Model(), start("SeamLight")
spine = [Vector(p) for p in ((0, .022, -.066), (0, .008, -.030), (0, .000, .010), (0, -.010, .044), (0, -.034, .068), (0, -.070, .078), (0, -.104, .077))]
pts = [Vector(p) for p in catmull([list(p) for p in spine], 7)]
size = catmull([[.0125, .0155], [.0135, .0175], [.0130, .0165], [.0115, .0140], [.0105, .0115], [.0095, .0095], [.0085, .0085]], 7)
loops = []
for i, (p, (a, b)) in enumerate(zip(pts, size)):
    t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
    n = X.cross(t).normalized()
    loops.append([p + X * (a * math.cos(q)) + n * (b * math.sin(q)) for q in (2 * math.pi * k / 26 for k in range(26))])
cut = 27
m.loops(loops[:cut + 1], "Sand grip", S)
m.loops([[c + (v - c) * 1.02 for v in l] for l, c in zip(loops[cut:], pts[cut:])], "Mist enamel", S)
m.ring(pts[cut], pts[cut + 1] - pts[cut - 1], .0122, .0018, "Champagne", S, sides=26, rnd=8)
m.blob(pts[0] + Vector((0, .003, -.004)), (.0128, .0158, .0110), "Champagne", S, u=24, v=12)
m.rbox((0, -.0125, .030), (.009, .007, .022), "Champagne", S, .003, Matrix.Rotation(math.radians(14), 4, "X"), seg=3)      # thumb bar
end = pts[-1]
m.tube(end, -Y, [(-.004, .0100, .0100), (.004, .0125, .0125), (.014, .0125, .0125), (.018, .0095, .0095)], "Champagne", S, sides=26, per=1)
m.tube(end + Vector((0, -.016, 0)), -Y, [(0, .0070, .0070), (.010, .0062, .0062), (.022, .0038, .0038), (.028, .0014, .0014)], L, S, sides=20)
for i in range(3):
    m.puck((0, -.050 - i * .010, .0885 + i * .0004), Z, .0026, .003, L, S, .0006, sides=12)
m.hose([(0, .014, -.078), (0, .010, -.092), (0, .022, -.099), (0, .030, -.090), (0, .024, -.077)], .0019, "Champagne", S, per=5, sides=8)            # hanging loop
body = part(m, "SeamLight_Body", root)
m = Model()
hinge = end + Vector((0, -.006, .0125))
c = end + Vector((0, -.004, 0))
m.loops([[c + Vector((r * math.cos(q), -y, r * math.sin(q))) for q in (math.radians(-50 + 280 * k / 22) for k in range(23))] for y, r in ((0, .0145), (.014, .0160), (.030, .0165), (.044, .0150))],
        "Clear shade", S, cap=False, closed=False)      # glare shade, open below so the work can be seen
m.puck(hinge + Vector((0, 0, .002)), X, .0034, .016, "Champagne", S, .0008, sides=14)
shade = part(m, "SeamLight_Shade", root, hinge)
turn(shade, "Shade_Open", 15, -100)
ex = [node("Grip_Main", (0, 0, 0), parent=root), node("Tip", end + Vector((0, -.046, 0)), parent=root), node("Holster", (0, .022, -.095), parent=root), cbox("Collision_SeamLight", (.036, .190, .195), (0, -.062, -.004), root)]
export(os.path.join(HERE, "seam_light.glb"), [root, body, shade, *ex], True)
