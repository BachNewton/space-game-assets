"""Builds the Stelk vacuum suit worn by crews of the Standing Order.

Run:  python ../tools/run_blender.py build_eva_suit.py [--draft]

Writes stelk_eva.glb and renders/22 to 24. Same skeleton and bone names as the crew member, plus one bone for the
sun shield. Slab armor over olive pressure cloth, a tall square helmet clear of the head inside it, thruster pack behind.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "build_character.py")).read().split("# ================================================================ CREW")[0])
import struct
import numpy as np

CLOTH = material("Pressure cloth", (.085, .097, .062), 0, .85)
ARMOR = material("Armor grey", (.36, .37, .35), .3, .45)
GLASS = material("Clear visor", (.30, .36, .32), 0, .03, alpha=.07)
LAMP = material("Suit lamp", (.66, .86, .035), 0, .4, 3.0)

# ---------------------------------------------------------------- torso: cloth, breast and back slabs, seals
stack([(.84, .150, .125, .004), (.92, .172, .142, .002), (1.00, .176, .144, 0), (1.09, .164, .132, 0), (1.20, .174, .136, 0), (1.34, .196, .142, .002),
       (1.44, .206, .130, .006), (1.485, .160, .110, .008), (1.52, .105, .105, .006), (1.555, .100, .102, .004)], CLOTH, ["hips", "spine", "chest"], sides=36, per=2, power=3)
for k in range(5):                             # bellows at the waist
    z = 1.075 + k * .024
    stack([(z - .009, .166, .134, 0), (z, .177, .145, 0), (z + .009, .166, .134, 0)], CLOTH, ["hips", "spine"], sides=32, per=1, power=3, cap=False)
stack([(1.195, .186, .148, 0), (1.205, .196, .158, 0), (1.30, .206, .165, 0), (1.415, .214, .160, .002), (1.462, .196, .142, .006), (1.490, .135, .122, .006)],
      ARMOR, ["chest"], sides=36, per=2, power=3.6)
stack([(.945, .180, .148, 0), (.950, .190, .158, 0), (1.045, .190, .158, 0), (1.050, .178, .146, 0)], ARMOR, ["hips"], sides=32, per=1, power=3.4)
stack([(1.488, .124, .126, .004), (1.494, .132, .134, .004), (1.548, .132, .134, .004), (1.553, .122, .124, .004)], STEEL, ["chest"], sides=36, per=1, power=2.8)
stack([(1.512, .134, .136, .004), (1.518, .1355, .1375, .004), (1.526, .134, .136, .004)], OCHRE, ["chest"], sides=36, per=1, power=2.8, cap=False)
block((0, -.176, 1.335), (.150, .040, .105), CLOTH, ["chest"], bevel=.008)                       # chest controls
for i in range(3):
    block((-.045 + i * .045, -.200, 1.352), (.030, .012, .030), STEEL, ["chest"], bevel=.003)
    block((-.045 + i * .045, -.199, 1.308), (.026, .010, .010), LAMP if i == 0 else OCHRE if i == 1 else EYE, ["chest"], bevel=.002)
for sx in (-1, 1):                             # hoses from the controls to the neck and pack
    tube(Vector((sx * .080, -.172, 1.33)), Vector((sx * .5, -.12, -.35)), [(0, .010, .010), (.06, .010, .010)], EYE, ["chest"], wide=Vector(Z), sides=8, per=1)
for a in (-150, -120, -60, -30):               # tool loops round the belt
    x, y = .196 * math.cos(math.radians(a)), .166 * math.sin(math.radians(a))
    x, y = x * 1.02, y * 1.02
    block((x, y - .006, .965), (.030, .014, .007), STEEL, ["hips"], bevel=.002)
    block((x, y - .012, .945), (.007, .007, .040), STEEL, ["hips"])
# tether ring on the left of the belt
ring_c, ring_loops = Vector((.075, -.182, .985)), []
for k in range(17):
    a = 2 * math.pi * k / 16
    c = ring_c + Vector((math.cos(a) * .026, -.004, math.sin(a) * .026))
    r = Vector((math.cos(a), 0, math.sin(a)))
    ring_loops.append([c + r * .005 * math.cos(t) + Vector(Y) * .005 * math.sin(t) for t in (2 * math.pi * j / 6 for j in range(6))])
loops_to_skin(ring_loops, OCHRE, ["hips"], cap=False)

# ---------------------------------------------------------------- limbs
for tag, sx in (("L", 1), ("R", -1)):
    m = lambda v: Vector((sx * v.x, v.y, v.z))
    o, d = m(SHOULDER), m(ARM)
    up, fore, hand = f"upper_arm_{tag}", f"forearm_{tag}", f"hand_{tag}"
    tube(o, d, [(-.034, .034, .032), (-.018, .060, .054), (.02, .071, .063), (.14, .066, .060), (.24, .061, .057), (.29, .059, .056), (.35, .059, .055), (.50, .052, .049), (.545, .049, .046)],
         CLOTH, [f"shoulder_{tag}", up, fore], sides=20, per=2, power=2.6)
    for t in (-.006, .016):                    # shoulder bearing
        tube(o, d, [(t, .074, .067), (t + .004, .080, .072), (t + .014, .080, .072), (t + .018, .074, .067)], STEEL, [up], sides=24, per=1, power=2.4)
    tube(o, d, [(.050, .074, .067), (.055, .079, .072), (.190, .074, .068), (.196, .068, .062)], ARMOR, [up], sides=22, per=1, power=3.2)
    for k in range(5):                         # elbow bellows
        t = .245 + k * .022
        tube(o, d, [(t - .008, .058, .055), (t, .069, .064), (t + .008, .058, .055)], CLOTH, [up, fore], sides=20, per=1, power=2.6, cap=False)
    tube(o, d, [(.372, .062, .057), (.377, .067, .062), (.492, .061, .057), (.498, .056, .052)], ARMOR, [fore], sides=22, per=1, power=3.2)
    tube(o, d, [(.515, .054, .050), (.519, .059, .055), (.545, .059, .055), (.549, .053, .049)], OCHRE, [fore], sides=22, per=1, power=2.6)       # wrist seal
    if tag == "L":                             # wrist display, on the outside of the forearm
        p = o + d * .435 + Vector((sx * .066, 0, 0))
        block(p, (.016, .070, .090), EYE, [fore], bevel=.004)
        block(p + Vector((sx * .008, -.006, .014)), (.004, .044, .036), LAMP, [fore])
    stelk_hand(CLOTH, tag, sx, grow=.0055)
    thigh, shin, foot = f"thigh_{tag}", f"shin_{tag}", f"foot_{tag}"
    stack([(.150, .056, .062, .012), (.205, .062, .070, .010), (.26, .073, .080, .008), (.42, .074, .080, .002), (.52, .074, .079, -.002), (.66, .083, .090, 0), (.82, .090, .102, .002), (.95, .072, .090, .002)],
          CLOTH, [thigh, shin], x=sx * .104, sides=20, per=2, power=2.6)
    for z0, z1, a, b, bone in ((.625, .810, .092, .102, thigh), (.224, .405, .082, .090, shin)):       # thigh and shin slabs
        stack([(z0, a - .008, b - .008, 0), (z0 + .006, a - .001, b - .001, 0), (z1 - .006, a + .004, b + .004, 0), (z1, a - .004, b - .004, 0)], ARMOR, [bone], x=sx * .106, sides=22, per=1, power=3.4)
    for k in range(5):
        z = .475 + k * .023
        stack([(z - .008, .073, .078, -.002), (z, .084, .089, -.002), (z + .008, .073, .078, -.002)], CLOTH, [thigh, shin], x=sx * .105, sides=20, per=1, power=2.6, cap=False)
    block((sx * .105, -.098, .520), (.086, .022, .082), ARMOR, [shin], bevel=.008)                   # knee plate
    stack([(.028, .062, .150, -.046), (.045, .064, .152, -.046), (.075, .062, .138, -.038), (.105, .058, .100, -.014), (.130, .052, .066, .006), (.150, .046, .056, .010)],
          ARMOR, [foot], x=sx * .110, sides=24, per=2, power=2.8)
    stack([(.112, .060, .070, .008), (.116, .073, .082, .008), (.150, .078, .087, .008), (.205, .080, .089, .008), (.214, .080, .089, .008), (.218, .068, .076, .008)],
          ARMOR, [shin], x=sx * .108, sides=24, per=1, power=2.8)                                 # rigid cuff: the ankle turns inside it
    for z in (.124, .204):
        stack([(z - .006, .070, .080, .008), (z - .004, .083, .092, .008), (z + .004, .083, .092, .008), (z + .006, .070, .080, .008)], STEEL, [shin], x=sx * .108, sides=24, per=1, power=2.8, cap=False)
    stack([(0, .064, .150, -.046), (.004, .068, .155, -.046), (.024, .068, .155, -.046), (.030, .062, .148, -.046)], STEEL, [foot], x=sx * .110, sides=24, per=1, power=3.2)   # magnet sole
    for y in (-.150, .045):
        block((sx * .110, y, .016), (.140, .030, .014), OCHRE, [foot], bevel=.003)

# ---------------------------------------------------------------- helmet, tall and square like the head inside it
N = 48
HELMET = [(1.545, .118, .122), (1.562, .134, .148), (1.615, .140, .156), (1.632, .1405, .157), (1.70, .141, .158), (1.77, .141, .158), (1.838, .1405, .157), (1.862, .136, .146), (1.884, .120, .124), (1.898, .088, .088)]
ring = [rounded(k, N, 4.2) for k in range(N)]
loops = [[Vector((rx * c, .002 + ry * s, z)) for c, s in ring] for z, rx, ry in HELMET]
shell = loops_to_skin(loops, ARMOR, ["head"])
for f in {f for loop in shell for v in loop for f in v.link_faces}:
    c = f.calc_center_median()
    if 1.632 < c.z < 1.838 and c.y < .015:
        f.material_index = GLASS
edge = [k for k in range(N) if ring[k][1] < .11]
edge = sorted(edge, key=lambda k: math.atan2(ring[k][0], -ring[k][1]))
for z in (1.632, 1.838):                       # visor frame, straight across and round both sides
    pts = [Vector((ring[k][0] * .1405, .002 + ring[k][1] * .157, z)) for k in edge]
    out = [Vector((ring[k][0], ring[k][1], 0)).normalized() for k in edge]
    loops_to_skin([[p + n * a + Vector(Z) * b for a, b in ((-.004, -.008), (.007, -.008), (.007, .008), (-.004, .008))] for p, n in zip(pts, out)], STEEL, ["head"])
for k in (edge[0], edge[-1]):
    block((ring[k][0] * .143, .002 + ring[k][1] * .157, 1.735), (.014, .016, .222), STEEL, ["head"], bevel=.003)
stack([(1.538, .118, .120, .002), (1.543, .127, .130, .002), (1.562, .134, .140, .002), (1.568, .126, .132, .002)], STEEL, ["head"], sides=32, per=1, power=3)
for sx in (-1, 1):                             # lamps beside the visor, shield pivots behind them
    tube(Vector((sx * .158, -.030, 1.600)), Vector((0, -1, 0)), [(-.030, .014, .014), (-.026, .021, .021), (.045, .024, .024), (.050, .022, .022)], CLOTH, ["head"], wide=Vector(X), sides=16, per=1, power=3.4)
    tube(Vector((sx * .158, -.030, 1.600)), Vector((0, -1, 0)), [(.046, .018, .018), (.0525, .018, .018)], LAMP, ["head"], wide=Vector(X), sides=14, per=1, power=3.4)
    tube(Vector((sx * .136, .004, 1.735)), Vector((sx, 0, 0)), [(0, .030, .030), (.010, .030, .030), (.014, .024, .024)], STEEL, ["head"], wide=Vector(Y), sides=18, per=1)

# ---------------------------------------------------------------- life support and thruster pack
PACK = ["chest"]
block((0, .235, 1.300), (.330, .150, .460), ARMOR, PACK, bevel=.022)
block((0, .318, 1.360), (.250, .030, .240), CLOTH, PACK, bevel=.010)
for k in range(6):                             # radiator slats, the hull's language again
    block((0, .335, 1.270 + k * .036), (.220, .008, .014), STEEL, PACK)
for sx in (-1, 1):
    stack([(1.085, .010, .010, .245), (1.095, .044, .044, .245), (1.27, .044, .044, .245), (1.28, .010, .010, .245)], STEEL, PACK, x=sx * .205, sides=16, per=1)
    block((sx * .110, .300, 1.125), (.070, .040, .060), OCHRE, PACK, bevel=.006)
    block((sx * .150, .060, 1.478), (.052, .190, .022), CLOTH, PACK, bevel=.006)                 # harness over the shoulder
rcs = []


def thruster(p, d):
    p, d = Vector(p), Vector(d).normalized()
    tube(p, d, [(0, .008, .008), (.012, .010, .010), (.034, .017, .017)], STEEL, PACK, wide=d.orthogonal().normalized(), sides=10, per=1)
    tube(p, d, [(.030, .012, .012), (.0345, .012, .012)], EYE, PACK, wide=d.orthogonal().normalized(), sides=10, per=1)
    rcs.append((p + d * .036, d))


for sx in (-1, 1):
    for z, sz in ((1.590, 1), (1.020, -1)):
        x = .365 if sz > 0 else .345
        tube(Vector((sx * .13, .255, 1.48 if sz > 0 else 1.12)), Vector((sx * (x - .13), .0, z - (1.48 if sz > 0 else 1.12))), [(0, .018, .018), (.25, .016, .016)], STEEL, PACK, wide=Vector(Y), sides=10, per=1)
        block((sx * x, .255, z), (.056, .060, .060), CLOTH, PACK, bevel=.010)
        thruster((sx * (x + .026), .255, z), (sx, 0, 0))
        thruster((sx * x, .255, z + sz * .028), (0, 0, sz))
        thruster((sx * x, .283, z), (0, 1, 0))
        thruster((sx * (x + .012), .228, z), (sx * .45, -1, 0))

rig, suit = finish("StelkSuit", "StelkSuitRig")
head = stelk_head(rig, low=1.500)


def head_room():
    """Smallest gap between the head in every expression and the helmet, in millimetres."""
    from mathutils.bvhtree import BVHTree
    names_ = [m.name for m in suit.data.materials]
    shell_ = [p for p in suit.data.polygons if names_[p.material_index] in ("Armor grey", "Clear visor", "Dull steel", "Pressure cloth") and p.center.z > 1.54]
    tree = BVHTree.FromPolygons([v.co for v in suit.data.vertices], [tuple(p.vertices) for p in shell_])
    worst = (9, "", None)
    for k in head.data.shape_keys.key_blocks:
        for d in k.data:
            if d.co.z > 1.575:                 # the neck passes through the collar ring
                hit = tree.find_nearest(d.co)
                if hit[3] < worst[0]:
                    worst = (hit[3], k.name, tuple(round(c, 3) for c in d.co))
    print("HEADROOM", round(worst[0] * 1000, 1), "mm in", worst[1], worst[2])


head_room()

# sun shield: a curved plate on two arms, swinging down from the crown over the visor
PIVOT = Vector((0, .004, 1.735))
BONES["visor"] = (PIVOT, PIVOT + Vector((0, 0, .12)), "head")
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
eb = rig.data.edit_bones.new("visor")
eb.head, eb.tail, eb.parent = *BONES["visor"][:2], rig.data.edit_bones["head"]
bpy.ops.object.mode_set(mode="OBJECT")
R = .200                                       # clears the corners of the helmet all the way round
at = lambda a, r, x: PIVOT + Vector((x, -math.cos(a) * r, math.sin(a) * r))
loops = []
for k in range(17):                            # modelled closed, across the face
    a = math.radians(-33 + 66 * k / 16)
    loops.append([at(a, R - .003, -.150), at(a, R + .006, -.146), at(a, R + .012, 0), at(a, R + .006, .146), at(a, R - .003, .150), at(a, R - .001, 0)])
loops_to_skin(loops, OCHRE, ["visor"])
for k in range(5):
    a = math.radians(-28 + 14 * k)
    block(at(a, R + .012, 0), (.240, .008, .010), STEEL, ["visor"], Matrix.Rotation(-a, 4, "X"))
for sx in (-1, 1):
    for a in (-24, 24):
        p, q = PIVOT + Vector((sx * .152, 0, 0)), at(math.radians(a), R, sx * .147)
        tube(p, q - p, [(0, .008, .005), ((q - p).length, .008, .005)], STEEL, ["visor"], wide=Vector(X).cross(q - p).normalized(), sides=8, per=1)
_, shield = finish("SunShield", "StelkSuitRig")
del BONES["visor"]


def swing(frame, degrees):
    pb = rig.pose.bones["visor"]
    pb.rotation_mode = "QUATERNION"
    rest = pb.bone.matrix_local.to_quaternion()
    pb.rotation_quaternion = rest.inverted() @ Quaternion(X, math.radians(degrees)) @ rest
    pb.keyframe_insert("rotation_quaternion", frame=frame)


UP = -92                                       # stowed over the crown
hand_sockets(rig)
socket(rig, "Tether", "hips", ring_c + Vector((0, -.01, -.026)))
for t, s in (("L", 1), ("R", -1)):
    socket(rig, f"Lamp_{t}", "head", (s * .158, -.084, 1.600))
for k, (p, d) in enumerate(rcs):
    socket(rig, f"RCS_{k + 1:02d}", "chest", p, Vector((0, -1, 0)).rotation_difference(d) if d.y < .999 else Quaternion(Z, math.pi))
cap_me = bpy.data.meshes.new("Collision_Suit")
bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
for v in bm.verts:                             # capsule, one collider for player movement
    v.co = Vector((v.co.x * .40, .06 + v.co.y * .40, .975 + v.co.z * .40 + math.copysign(.555, v.co.z) * (abs(v.co.z) > .01)))
bm.to_mesh(cap_me)
bm.free()
bm = bmesh.new()
cap_me.uv_layers.new(name="UVMap")
capsule = bpy.data.objects.new("Collision_Suit", cap_me)
bpy.context.collection.objects.link(capsule)
capsule.parent, capsule.hide_render = rig, True


def control_check():
    """Can the pack push and turn the wearer both ways on every axis without unwanted motion?"""
    centre = Vector((0, .07, 1.06))
    A = np.array([[*(-d), *((p - centre).cross(-d) * 4)] for p, d in rcs]).T
    bad = []
    for axis in range(6):
        for sign in (1, -1):
            want, x = np.zeros(6), np.zeros(A.shape[1])
            want[axis] = sign
            step = 1 / np.linalg.norm(A.T @ A, 2)
            for _ in range(6000):
                x = np.maximum(x - step * (A.T @ (A @ x - want)), 0)
            if np.linalg.norm(A @ x - want) > .05:
                bad.append(("push x", "push y", "push z", "turn x", "turn y", "turn z")[axis] + "+-"[sign < 0])
    print("CONTROL suit", "MISSING " + ", ".join(bad) if bad else "all 12 directions OK")


control_check()

# ---------------------------------------------------------------- clips, all in place
def drift(t):
    s, c = math.sin(t), math.cos(t)
    return dict(aims={"upper_arm_L": (.55, -.30 + .06 * s, -1), "upper_arm_R": (-.55, -.34 - .06 * s, -1), "forearm_L": (.18, -.85, -.55 + .10 * s), "forearm_R": (-.18, -.85, -.50 - .10 * s),
                      "hand_L": (.05, -1, -.35), "hand_R": (-.05, -1, -.30), "fingers_L": (0, -1, -.8), "fingers_R": (0, -1, -.75),
                      "thigh_L": (.12, -.34 - .05 * s, -1), "thigh_R": (-.12, -.20 + .05 * s, -1), "shin_L": (.06, .34, -1), "shin_R": (-.06, .46 + .06 * s, -1), "foot_L": (.05, -.8, -.9), "foot_R": (-.05, -.7, -1)},
                turns={"hips": [(X, 3 + 1.5 * c), (Y, 1.5 * s)], "chest": [(X, 2 * s)], "head": [(X, -4 - 1.5 * s), (Z, 5 * c)]})


STAND = {**both("upper_arm", .34, -.02, -1), **both("forearm", .16, -.30, -1), **both("hand", .10, -.25, -1), **both("fingers", 0, -.45, -1)}
floating = clip(rig, "EVA_Float", [(1 + 15 * k, drift(2 * math.pi * k / 8)) for k in range(9)])


def stride(t):
    """Magnetic walk: one sole always flat and locked, the other peeled off heel first and planted again."""
    aims, reach = dict(STAND), []
    for tag, sx, p in (("L", 1, t % 1), ("R", -1, (t + .5) % 1)):
        if p < .5:                             # planted, passing back under the body
            y, lift = -.17 + .34 * p * 2, 0.0
        else:
            u = (p - .5) * 2
            y, lift = .17 - .34 * (u * u * (3 - 2 * u)), .10 * math.sin(math.pi * u)
        reach.append((tag, sx, y, lift, .45 * math.sin(math.pi * max(p - .5, 0) * 2)))
        swing_ = -y * 1.1
        aims[f"upper_arm_{tag}"] = (sx * .34, .05 + swing_ * .9, -1)
        aims[f"forearm_{tag}"] = (sx * .16, -.35 + swing_ * .6, -1)
    drop, a, b = .035, .4301, .4203
    for tag, sx, y, lift, tip in reach:        # two-bone leg solved for the ankle
        hip, ankle = Vector((0, 0, .95 - drop)), Vector((0, .012 + y, .10 + lift))
        v = ankle - hip
        r = min(v.length, (a + b) * .999)
        bend = math.acos((a * a + r * r - b * b) / (2 * a * r))
        th = Quaternion(X, -bend) @ v.normalized()
        aims[f"thigh_{tag}"] = (sx * .014, th.y, th.z)
        sh = (ankle - (hip + th * a)).normalized()
        aims[f"shin_{tag}"] = (sx * .01, sh.y, sh.z)
        aims[f"foot_{tag}"] = (0, -.152, -.07 - tip * .25)
    return dict(aims=aims, turns={"chest": [(X, -4)], "head": [(X, 3)]}, drop=drop)


walk = clip(rig, "EVA_Walk", [(1 + 5 * k, stride(k / 12)) for k in range(13)])
rest_pose = drift(0)
grab = dict(aims={**rest_pose["aims"], "upper_arm_R": (-.16, -1, .42), "forearm_R": (.10, -1, .62), "hand_R": (.05, -1, .40), "fingers_R": (0, -1, .30)},
            turns={"hips": [(X, 6)], "chest": [(X, 4), (Z, 12)], "head": [(X, -10), (Z, -6)]})
closed = dict(aims={**grab["aims"], "fingers_R": (0, -.35, -1)}, turns=grab["turns"])
reach = clip(rig, "EVA_Reach", [(1, rest_pose), (20, grab), (28, closed), (45, closed), (61, rest_pose)])
rig.animation_data.action = bpy.data.actions.new("Visor_Close")
for f in range(1, 32, 3):
    u = (f - 1) / 30
    swing(f, UP * (1 - u * u * (3 - 2 * u)))
act, slot = rig.animation_data.action, rig.animation_data.action_slot
track = rig.animation_data.nla_tracks.new()
track.name = "Visor_Close"
track.strips.new("Visor_Close", 1, act).action_slot = slot
track.mute = True
rig.animation_data.action = None
swing_rest = Quaternion(X, math.radians(UP))
pb = rig.pose.bones["visor"]
rest = pb.bone.matrix_local.to_quaternion()
pb.rotation_quaternion = rest.inverted() @ swing_rest @ rest
export_rig(rig, "stelk_eva.glb", 121)


def visor_alone(path):
    """Leaves the shield to Visor_Close: that clip moves nothing else, no other clip touches it, and it rests raised."""
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    j, rest_ = json.loads(raw[20:20 + n]), raw[20 + n:]
    node = next(i for i, x in enumerate(j["nodes"]) if x["name"] == "visor")
    for a in j["animations"]:
        alone = a["name"] == "Visor_Close"
        a["channels"] = [c for c in a["channels"] if (c["target"]["node"] == node) == alone and (not alone or c["target"]["path"] == "rotation")]
        used = sorted({c["sampler"] for c in a["channels"]})
        a["samplers"] = [a["samplers"][k] for k in used]
        for c in a["channels"]:
            c["sampler"] = used.index(c["sampler"])
        if alone:
            acc = j["accessors"][a["samplers"][0]["output"]]
            at_ = 8 + j["bufferViews"][acc["bufferView"]].get("byteOffset", 0) + acc.get("byteOffset", 0)
            j["nodes"][node]["rotation"] = list(struct.unpack("<4f", rest_[at_:at_ + 16]))
        print("CLIP", a["name"], "channels", len(a["channels"]))
    text = json.dumps(j, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    open(path, "wb").write(struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(rest_)) + struct.pack("<I4s", len(text), b"JSON") + text + rest_)


visor_alone(os.path.join(HERE, "stelk_eva.glb"))
write_tones("stelk_eva.glb")


def racked_suit():
    """The same suit, empty and lighter, for the airlock racks: thruster arms folded away, shield down."""
    keep = pb.rotation_quaternion.copy()
    rig.animation_data.action = bpy.data.actions.new("Rack")
    pose(rig, 1, aims={**both("upper_arm", .10, 0, -1), **both("forearm", .02, -.04, -1), **both("hand", .02, -.04, -1), **both("fingers", 0, -.2, -1), **both("fingertips", 0, -.4, -1)})
    pb.rotation_quaternion = (1, 0, 0, 0)
    bpy.context.view_layer.update()
    whole = bmesh.new()
    dg = bpy.context.evaluated_depsgraph_get()
    names = []
    for ob in (suit, shield):
        me = ob.evaluated_get(dg).to_mesh()
        start = len(whole.faces)
        whole.from_mesh(me)
        whole.faces.ensure_lookup_table()
        for f in whole.faces[start:]:
            m = me.materials[f.material_index].name
            if m not in names:
                names.append(m)
            f.material_index = names.index(m)
        ob.evaluated_get(dg).to_mesh_clear()
    gone = []
    for f in whole.faces:
        c, m = f.calc_center_median(), names[f.material_index]
        if m == "Stelk skin" or (c.y > .2 and abs(c.x) > .262):
            gone.append(f)
    bmesh.ops.delete(whole, geom=gone, context="FACES")
    me = bpy.data.meshes.new("RackedSuit")
    whole.to_mesh(me)
    whole.free()
    for m in names:
        me.materials.append(bpy.data.materials[m])
    ob = bpy.data.objects.new("RackedSuit", me)
    bpy.context.collection.objects.link(ob)
    total = sum(len(p.vertices) - 2 for p in me.polygons)
    mod = ob.modifiers.new("Lighter", "DECIMATE")
    mod.ratio = 1500 / total
    light_ = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    ob.data = light_
    bpy.data.libraries.write(os.path.join(HERE, "stelk_eva_rack.blend"), {ob})
    print("BUILD racked suit triangles", sum(len(p.vertices) - 2 for p in light_.polygons))
    bpy.data.objects.remove(ob)
    rig.animation_data.action = None
    pb.rotation_quaternion = keep


racked_suit()
if "--model" in sys.argv:                      # the ship's racks need this suit before the ship can be pictured
    sys.exit(0)
print("BUILD suit triangles", count(rig), "height", round(max(v.co.z for v in suit.data.vertices), 3))

# ---------------------------------------------------------------- renders
studio()
scene.eevee.use_raytracing = False
show(rig, floating, 1)
rig.location.z = .10
shoot("22_eva_front", (-1.7, -4.4, 1.55), (0, 0, 1.08), 70, (900, 1200))
shoot("23_eva_back", (2.1, 4.1, 1.9), (0, .05, 1.08), 70, (900, 1200))
rig.location.z = 0
# spacewalk: beside the ship's port-side airlock, true scale
for ob in list(bpy.data.objects):
    if ob.type == "LIGHT" or ob.name == "Studio floor":
        bpy.data.objects.remove(ob)
have = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "standing_order.glb"))
for ob in set(bpy.data.objects) - have:
    if ob.name.startswith(("Collision_", "Trigger_", "BayField")):
        ob.hide_render = True
    if ob.name.startswith("AirlockDoor_01"):
        ob.animation_data_clear()
        ob.location.y -= 0
        ob.location = (ob.location.x, ob.location.y + 1.55, ob.location.z)
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.020, .026, .036, 1)
show(rig, reach, 24)
lock = Vector((27.75, -14.45, 0))
rig.location, rig.rotation_euler = lock + Vector((1.25, .95, -1.0)), (math.radians(5), 0, math.radians(-42))
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy, sun.data.angle, sun.data.color = 4.2, .01, (1, .96, .88)
sun.rotation_euler = Vector((-.62, .30, -.62)).to_track_quat("-Z", "Y").to_euler()
bpy.context.collection.objects.link(sun)
fills = []
for d, e, c in (((-.55, .80, -.10), 1.5, (.90, 1, .72)), ((-.70, -.55, .25), .7, (.70, .84, 1))):      # light thrown back by the gate and the hull
    f = bpy.data.objects.new("Fill", bpy.data.lights.new("Fill", "SUN"))
    f.data.energy, f.data.angle, f.data.color = e, .5, c
    f.rotation_euler = Vector(d).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(f)
    fills.append(f)
area(lock + Vector((-.9, 0, .6)), 25, .5, (1, .8, .5), lock + Vector((2, 0, -.4)))
area(lock + Vector((7, 6, 1)), 160, 3, (.72, .85, 1), lock + Vector((1, 1, 0)))
shoot("24_eva_spacewalk", lock + Vector((4.7, 6.2, 1.7)), lock + Vector((1.9, -.6, .55)), 27, (1600, 900))
# inside the same airlock: outer door shut, inner door raised, one suited official on the marked plate
for ob in bpy.data.objects:
    if ob.name.startswith("AirlockDoor_01"):
        ob.location.y -= 1.55
    if ob.name.startswith("AirlockInnerDoor_01"):
        ob.animation_data_clear()
        ob.location.z += 2.12
show(rig, floating, 1)
inside = lambda x, y, z: lock + Vector((-y, x, z))        # x across the room, y inboard from the outer door
rig.location, rig.rotation_euler = inside(-.05, 4.25, -1.18), (0, 0, math.radians(68))
sun.hide_render = True
for ob in list(bpy.data.objects):
    if ob.type == "LIGHT" and ob is not sun:
        bpy.data.objects.remove(ob)
for x, y, e, c in ((.2, 2.4, 75, (1, .95, .80)), (-.3, 4.3, 75, (1, .95, .80)), (0, 7.4, 80, (1, .84, .60)), (-1.3, 2.2, 30, (1, .95, .80))):
    area(inside(x, y, 1.12), e, .8, c, inside(x, y, -1))
shoot("28_airlock_inside", inside(-1.35, 1.95, .72), inside(.45, 4.6, -.30), 18, (1600, 900))
print("ALL DONE")
