"""Builds the Kesh spacewalk suit on the same body, skeleton and face as the crew member.

Run:  python ..\\tools\\run_blender.py build_eva_suit.py   optional: --only 22_eva_front (or none)  --out DIR  --draft

Writes kesh_eva.glb and renders 22 and 23 (24 comes from render_people.py). One extra bone, sun_shield, slides the shield
over the clear visor: only Visor_Close moves it, so the game can layer that clip over any other. All clips stay in place.
The helmet, thruster and magnetic-boot method follows open-horizon/build_eva_suit.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kesh import *  # noqa: E402,F403
from movement import build as move  # noqa: E402

ONLY, OUT = options(sys.argv)
scene = start()
C, mats = paints(cloth=("Suit cloth", (.155, .150, .205), 0, .80), joint=("Joint bellows", (.030, .031, .036), 0, .75), shell=("Lacquered shell", (.014, .016, .055), .40, .26),
                 rubber=("Dark rubber", (.012, .012, .013), 0, .55), visor=("Clear visor", (.80, .88, .84), 0, .03), shield=("Sun shield", (.13, .17, .025), .9, .18),
                 count=("Count mark", (.42, .66, .035), 0, .55), lamp=("Suit lamp", SIGNAL, 0, .4, 2.2))
CLOTH, JOINT, SHELL_, RUBBER, VISOR, SHIELD, TRIM, LAMP = (C[k] for k in ("cloth", "joint", "shell", "rubber", "visor", "shield", "count", "lamp"))
mats[VISOR].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .06
mats[VISOR].surface_render_method = "BLENDED"
b_ = mats[SHELL_].node_tree.nodes["Principled BSDF"]
b_.inputs["Coat Weight"].default_value, b_.inputs["Coat Roughness"].default_value = .7, .12
HC, HR = Vector((0, -.010, 1.826)), Vector((.190, .202, .206))       # helmet centre and radii: the head clears it with the mouth wide open
EXTRA = {"sun_shield": (HC.copy(), HC + Vector((0, -.1, 0)), "head")}
SOLE = .032                                                          # thickness of the magnetic soles below the bare feet
PODX, PODY = .335, .330
jets = []


def on_helmet(az, el, k=1.0):
    """Point on the helmet: azimuth 0 faces forward, elevation 0 is level."""
    a, e = rad(az), rad(el)
    return HC + Vector((HR.x * k * math.sin(a) * math.cos(e), -HR.y * k * math.cos(a) * math.cos(e), HR.z * k * math.sin(e)))


def helmet_patch(b, az0, az1, el0, el1, na, ne, k0, k1, mat, bones):
    start = set(b.bm.verts)

    def f(i, j):
        p = on_helmet(i, j)
        return p, (p - HC).normalized()
    skin_patch(b.bm, f, az0, az1, el0, el1, na, ne, k0, k1, mat)
    b.adopt(start, bones)
    b.bm.faces.ensure_lookup_table()
    for v in b.owners[-1][0]:
        for q in v.link_faces:
            q.smooth = True


def skin_patch(bm, f, u0, u1, v0, v1, nu, nv, k0, k1, mat):
    """Curved plate between two offsets of a surface f(u, v) -> point, normal."""
    grid = []
    for k in (k0, k1):
        grid.append([])
        for i in range(nu + 1):
            row = []
            for j in range(nv + 1):
                p, n = f(u0 + (u1 - u0) * i / nu, v0 + (v1 - v0) * j / nv)
                row.append(bm.verts.new(p + n * k))
            grid[-1].append(row)
    a, b = grid
    faces = []
    for i in range(nu):
        for j in range(nv):
            faces.append(bm.faces.new((b[i][j], b[i + 1][j], b[i + 1][j + 1], b[i][j + 1])))
            faces.append(bm.faces.new((a[i][j], a[i][j + 1], a[i + 1][j + 1], a[i + 1][j])))
    edge = [(i, 0) for i in range(nu)] + [(nu, j) for j in range(nv)] + [(i, nv) for i in range(nu, 0, -1)] + [(0, j) for j in range(nv, 0, -1)]
    for (i, j), (k, l) in zip(edge, edge[1:] + edge[:1]):
        faces.append(bm.faces.new((a[i][j], a[k][l], b[k][l], b[i][j])))
    for q in faces:
        q.material_index = mat
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def lathe(b, a, z, profile, mat, bones, seg=12, cap=None):
    """Turned part from a to z; profile is (share of the length, radius)."""
    a, z = Vector(a), Vector(z)
    start_ = set(b.bm.verts)
    fr = frame(a, z - a, X if abs((z - a).normalized().x) < .8 else Z)
    turned(b.bm, fr, [(r, t * (z - a).length) for t, r in profile], mat, seg, True, (cap if cap is not None else mat, cap if cap is not None else mat))
    b.adopt(start_, bones)


def bellows(z0, z1, n, r0, r1):
    return [(z0 + (z1 - z0) * i / (2 * n), (r0 + (r1 - r0) * i / (2 * n)) * (1.05 if i % 2 else .96)) for i in range(2 * n + 1)]


def suit():
    b = Body()
    trunk, chest = ["hips", "spine", "chest"], ["chest"]
    # soft pelvis, bellows waist, lacquered upper shell
    b.stack([(.878, .120, .110, .010), (.905, .196, .158, .008), (.97, .220, .176, .006), (1.045, .214, .168, .003)], CLOTH, ["hips"], sides=28, per=2)
    b.stack([(z, r * 1.00, r * .775, .002) for z, r in bellows(1.035, 1.165, 3, .213, .213)], JOINT, trunk, sides=32, per=1)
    b.stack([(1.150, .210, .158, .001), (1.158, .238, .180, .001), (1.28, .264, .197, .002), (1.39, .280, .204, .004), (1.47, .266, .192, .008), (1.53, .230, .176, .010), (1.58, .190, .168, .008),
             (1.612, .160, .160, .004)], SHELL_, ["spine", "chest"], sides=32, per=2)
    b.stack([(1.152, .228, .172, .001), (1.155, .2455, .1875, .001), (1.176, .2490, .1905, .001), (1.180, .234, .178, .001)], TRIM, ["spine", "chest"], sides=36, per=1)
    ring = lambda rows, mat: b.skin([[Vector((r * math.cos(a), -.004 + r * math.sin(a), z)) for a in (2 * math.pi * k / 36 for k in range(36))] for z, r in rows], mat, chest, cap=False)
    ring([(1.600, .150), (1.603, .168), (1.640, .168), (1.642, .150)], RUBBER)                                    # neck seal
    ring([(1.640, .150), (1.642, .176), (1.646, .179), (1.680, .179), (1.684, .176), (1.684, .158), (1.660, .154), (1.640, .140), (1.626, .112), (1.612, .080)], JOINT)     # locking ring, open to the head
    for k in range(6):                                                                                            # latches on the ring
        a = rad(30 + 60 * k)
        b.block(T((.181 * math.cos(a), -.004 + .181 * math.sin(a), 1.663)) @ Matrix.Rotation(a, 4, "Z"), (.014, .040, .026), TRIM, chest, .003)
    face = lambda x, y, z: T((x, y, z)) @ R(-4, "X")                                                              # chest control unit
    b.block(face(0, -.214, 1.315), (.215, .056, .135), JOINT, chest, .012)
    b.block(face(0, -.244, 1.350), (.160, .010, .040), RUBBER, chest, .003)
    for i, x in enumerate((-.053, 0, .053)):
        b.block(face(x, -.251, 1.350), (.036, .006, .022), LAMP, chest, 0)
        b.block(face(x, -.245, 1.285), (.030, .018, .028), TRIM if i == 1 else CLOTH, chest, .004)
    b.block(T((.158, -.176, 1.455)) @ Matrix.Rotation(rad(33), 4, "Z") @ R(-16, "X"), (.060, .010, .014), TRIM, chest, .002)      # the count
    torus(b, (0, -.200, 1.095), .027, .0065, TRIM, ["hips"], (1, 0, 0))                                           # tether ring at the waist
    b.block(T((0, -.176, 1.115)), (.052, .032, .026), RUBBER, ["hips"], .004)

    for tag, sx in S.items():
        o, d = limb(tag)
        up, fore = [f"upper_arm_{tag}"], [f"upper_arm_{tag}", f"forearm_{tag}"]
        b.tube(o, d, [(-.085, .055, .055), (-.045, .088, .086), (0, .096, .092), (.09, .092, .088), (.115, .084, .080)], JOINT, [f"shoulder_{tag}", *up], sides=24)
        b.tube(o, d, [(-.040, .060, .060), (-.030, .092, .090), (.02, .108, .103), (.085, .106, .101), (.092, .092, .088)], SHELL_, up, sides=24)      # shoulder cup
        b.tube(o, d, [(.098, .082, .078), (.104, .0935, .0885), (.20, .083, .080), (.212, .066, .064)], CLOTH, up, sides=24)
        b.tube(o, d, [(t, r, r * .97) for t, r in bellows(.200, .385, 5, .078, .072)], JOINT, fore, per=1, sides=22)
        b.tube(o, d, [(.372, .058, .056), (.380, .0750, .0730), (.46, .072, .069), (.535, .065, .062), (.540, .050, .050)], CLOTH, [f"forearm_{tag}"], sides=24)
        b.tube(o, d, [(.532, .052, .052), (.535, .0705, .0680), (.562, .0705, .0680), (.565, .052, .052)], TRIM, [f"forearm_{tag}"], per=1, sides=24)                  # wrist lock
        b.tube(o, d, [(.555, .056, .051), (.580, .054, .046), (.604, .050, .034)], JOINT, [f"forearm_{tag}", f"hand_{tag}"])
        hand(b, tag, JOINT, fat=1.20)
        if tag == "L":                                                                                            # wrist display on the left forearm
            out = Vector((.766, 0, .643))
            m = Matrix((Vector((0, 1, 0)), d, out)).transposed().to_4x4()
            m.translation = o + d * .455 + out * .068
            b.block(m, (.066, .095, .028), RUBBER, [f"forearm_{tag}"], .005)
            m.translation = o + d * .455 + out * .083
            b.block(m, (.048, .072, .006), LAMP, [f"forearm_{tag}"], 0)
        x, leg = sx * .112, [f"thigh_{tag}", f"shin_{tag}"]
        b.stack([(.650, .098, .104, 0), (.665, .108, .116, 0), (.78, .113, .126, .002), (.88, .114, .134, .004), (.95, .098, .120, .005), (1.00, .070, .090, .005)], CLOTH, [f"thigh_{tag}"], x=x, sides=26, per=2)
        b.stack([(z, r, r * 1.07, -.002) for z, r in bellows(.440, .665, 6, .092, .103)], JOINT, leg, x=x, sides=24, per=1)
        b.block(T((x, -.106, .545)), (.122, .042, .135), SHELL_, [f"shin_{tag}"], .016)                           # knee guard
        x2 = sx * .118
        b.stack([(.205, .076, .082, .012), (.215, .087, .094, .012), (.33, .095, .103, .008), (.44, .094, .102, .002), (.452, .080, .086, .001)], CLOTH, [f"shin_{tag}"], x=x2, sides=24, per=2)
        b.stack([(z, r, r * 1.10, .012) for z, r in bellows(.100, .216, 3, .084, .084)], JOINT, [f"shin_{tag}", f"foot_{tag}"], x=sx * .121, sides=24, per=1)
        foot = [f"foot_{tag}"]
        b.stack([(-.010, .068, .158, -.045), (.02, .074, .163, -.045), (.058, .072, .152, -.038), (.095, .071, .112, -.010), (.128, .076, .086, .010)], SHELL_, foot, x=sx * .121, sides=28, per=2)
        b.stack([(-SOLE, .072, .163, -.045), (-SOLE + .004, .078, .170, -.045), (-.004, .078, .170, -.045), (.002, .072, .163, -.045)], RUBBER, foot, x=sx * .121, sides=28, per=1)      # magnetic sole
        b.stack([(-.002, .072, .163, -.045), (.001, .0795, .1715, -.045), (.011, .0795, .1715, -.045), (.014, .072, .163, -.045)], TRIM, foot, x=sx * .121, sides=28, per=1)
        for z in (.73, .81):                                                                                      # tool loops on the thigh
            torus(b, (sx * .232, -.01, z), .020, .0050, RUBBER, [f"thigh_{tag}"], (1, 0, 0), 10, 6)

    # life support in two lacquered shells either side of a spine, with a small thruster set at the corners
    b.block(T((0, .205, 1.365)), (.29, .07, .44), RUBBER, chest, .01)
    for sx in (-1, 1):
        b.stack([(1.095, .052, .050, .285), (1.112, .078, .070, .285), (1.25, .086, .078, .285), (1.50, .084, .074, .280), (1.585, .070, .060, .272), (1.605, .040, .036, .270)], SHELL_, chest, x=sx * .092, sides=20, per=2)
        b.stack([(1.180, .080, .072, .285), (1.183, .0885, .0815, .285), (1.198, .0890, .0820, .285), (1.201, .080, .072, .285)], TRIM, chest, x=sx * .092, sides=24, per=1)
    b.block(T((0, .335, 1.36)), (.060, .050, .36), JOINT, chest, .008)                                            # warm spine: fins over a dim light
    b.block(T((0, .362, 1.36)), (.030, .010, .30), LAMP, chest, 0)
    for i in range(7):
        b.block(T((0, .366, 1.225 + i * .045)), (.056, .020, .014), CLOTH, chest, .002)
    for sx in (-1, 1):
        for z in (1.12, 1.60):
            start_ = set(b.bm.verts)
            q = Vector((sx * PODX, PODY, z + (.075 if z > 1.3 else -.03)))
            rod(b.bm, (sx * .14, PODY - .03, z - (.06 if z > 1.3 else -.05)), q, .018, RUBBER, 8)
            b.adopt(start_, chest)
            lathe(b, q - Vector((0, 0, .044)), q + Vector((0, 0, .044)), ((0, .025), (.2, .038), (.8, .038), (1, .025)), SHELL_, chest)
            for dd in jet_dirs(sx, z > 1.3):
                p = q + dd * .030
                lathe(b, p, p + dd * .042, ((0, .009), (.4, .011), (1, .019)), JOINT, chest, 8, RUBBER)
                jets.append((q + dd * .072, dd))

    # helmet: hard shell with a wide visor, sliding sun shield, lamps
    H = ["head"]
    for az0, az1, el0, el1, na, ne in ((82, 278, -50, 88, 20, 12), (-82, 82, 50, 88, 16, 4), (-82, 82, -50, -36, 16, 2)):
        helmet_patch(b, az0, az1, el0, el1, na, ne, -.010, 0, SHELL_, H)
    helmet_patch(b, -84, 84, -38, 52, 20, 10, -.009, -.004, VISOR, H)
    for az0, az1, el0, el1, na, ne in ((-86, 86, 49, 53.5, 20, 1), (-86, 86, -40, -35.5, 20, 1), (-87, -81, -40, 53.5, 1, 10), (81, 87, -40, 53.5, 1, 10)):
        helmet_patch(b, az0, az1, el0, el1, na, ne, -.004, .008, JOINT, H)
    b.blob(HC + Vector((0, 0, HR.z * .985)), (.045, .045, .010), SHELL_, H)
    helmet_patch(b, -78, 78, -34, 48.5, 20, 9, .012, .018, SHIELD, ["sun_shield"])
    helmet_patch(b, -78, 78, -36, -32, 20, 1, .010, .026, RUBBER, ["sun_shield"])
    for sx in (-1, 1):                                                                                            # shield pivots and lamps
        c = HC + Vector((sx * (HR.x + .002), 0, .005))
        lathe(b, c, c + Vector((sx * .032, 0, 0)), ((0, .042), (.7, .042), (1, .030)), JOINT, H, 16)
        l = HC + Vector((sx * .196, -.052, .078))
        lathe(b, l + Vector((0, .055, 0)), l + Vector((0, -.028, 0)), ((0, .012), (.3, .027), (1, .030)), JOINT, H)
        lathe(b, l + Vector((0, -.022, 0)), l + Vector((0, -.033, 0)), ((0, .025), (1, .019)), LAMP, H)
    return b


def jet_dirs(sx, upper):
    """Exhaust directions for one corner: sideways, up or down, back, and forward past the shoulder or hip."""
    out = rad(8 if upper else 34)
    return [Vector((sx, 0, 0)), Vector((0, 0, 1 if upper else -1)), Vector((0, 1, 0)), Vector((sx * math.sin(out), -math.cos(out), 0))]


eva, body = suit().build("KeshEVA", mats, 40, EXTRA)
wearer = head(eva)
for tag in S:
    attach(eva, f"Hand_{tag}", f"hand_{tag}", palm(tag))
    attach(eva, f"Lamp_{tag}", "head", T(HC + Vector((S[tag] * .196, -.088, .078))))
attach(eva, "Tether", "hips", T((0, -.227, 1.095)))
for i, (p, dd) in enumerate(jets, 1):
    attach(eva, f"RCS_{i:02d}", "chest", T(p) @ dd.to_track_quat("-Y", "Z").to_matrix().to_4x4())
solid_ = helper_hull("Collision_Suit", [[Vector((.36 * math.cos(rad(a)) * k, .05 + .36 * math.sin(rad(a)) * k, z)) for a in range(0, 360, 30)] for z, k in ((-SOLE, .55), (.18, 1), (1.72, 1), (1.92, .75), (2.05, .3))], eva)
lift = T((0, 0, SOLE))                                               # everything rises by the sole, so the suit stands on the floor
for o in (body, wearer, solid_):
    o.data.transform(lift, shape_keys=True)
eva.data.transform(lift)
for h_, t_, _ in BONES.values():
    h_.z += SOLE
    t_.z += SOLE
SHOULDER.z += SOLE
HC.z += SOLE
bpy.context.view_layer.update()


# ---------------------------------------------------------------- clips
ANKLE = {t: BONES[f"foot_{t}"][0].copy() for t in "LR"}


def float_pose(u):
    """Weightless: limbs drift around a loose half-crouch."""
    w = lambda k, p=0: math.sin(2 * math.pi * (k * u + p))
    p = {"spine": [(X, 5 + 1.5 * w(1))], "chest": [(X, 3), (Z, 3 * w(1, .2))], "head": [(X, -9 - 2 * w(1)), (Z, 7 * w(1, .1))]}
    for t, s in S.items():
        q = .0 if s > 0 else .35
        p[f"upper_arm_{t}"] = [(Y, s * (-2 + 5 * w(1, q))), (X, -34 + 5 * w(1, q + .2))]
        p[f"forearm_{t}"] = [(X, -38 + 6 * w(1, q + .4)), (Z, -s * 14)]
        p[f"fingers_{t}"] = [(Y, s * 24)]
        p[f"fingertips_{t}"] = [(Y, s * 20)]
        p[f"thigh_{t}"] = [(X, -26 - (6 if s > 0 else -4) + 5 * w(1, q + .1)), (Y, -s * 6)]
        p[f"shin_{t}"] = [(X, 40 + 5 * w(1, q + .3))]
        p[f"foot_{t}"] = [(X, 18)]
    pose_rig(eva, p, (.012 * w(1), 0, .02 + .015 * w(1, .25)))


STRIDE, STANCE = .44, .62                                            # metres on the hull per planted foot, share of the cycle planted


def walk_pose(u):
    """Magnetic boots: one sole is always flat and moving back at a steady speed; the other peels off, swings low and clamps down."""
    c = lambda k, p=0: math.cos(2 * math.pi * (k * u + p))
    p = {"spine": [(X, 7)], "chest": [(X, 3), (Z, 4 * c(1))], "head": [(X, -7), (Z, -3 * c(1))]}
    for t, s in S.items():
        p[f"upper_arm_{t}"] = [(Y, s * 6), (X, -20 - s * 11 * c(1))]
        p[f"forearm_{t}"] = [(X, -34), (Z, -s * 8)]
        p[f"fingers_{t}"] = [(Y, s * 20)]
        p[f"fingertips_{t}"] = [(Y, s * 18)]
    pose_rig(eva, p, (.022 * math.sin(2 * math.pi * (u - .06)), 0, -.055 + .008 * c(2, .1)))
    for t, s in S.items():
        v = (u + (.5 if s < 0 else 0)) % 1
        a = ANKLE[t].copy()
        lift = pitch = 0
        if v < STANCE:
            y = -STRIDE / 2 + STRIDE * v / STANCE
        else:
            k = (v - STANCE) / (1 - STANCE)
            e = k * k * (3 - 2 * k)
            y = STRIDE / 2 - STRIDE * e
            lift, pitch = .085 * math.sin(math.pi * k), 20 * math.sin(math.pi * min(k * 1.5, 1)) * (1 - k)
        place_foot(eva, t, a + Vector((0, y, lift)), pitch)


def reach_pose(u):
    """Leans in, takes a hold with the right hand, steadies, and lets go."""
    k = min(max(min(u / .32, (1 - u) / .32), 0), 1)
    k = k * k * (3 - 2 * k)
    float_pose(0)
    p = {"spine": [(X, 5 + 7 * k)], "chest": [(X, 3 + 4 * k), (Z, 14 * k)], "head": [(X, -9 - 8 * k), (Z, -6 * k)]}
    for n in ("spine", "chest", "head"):
        pose_part(n, p[n])
    bpy.context.view_layer.update()
    start = eva.pose.bones["hand_R"].matrix @ eva.data.bones["hand_R"].matrix_local.inverted() @ palm("R")
    goal = T((-.32, -.56, 1.62)) @ R(74, "Y")
    m = Matrix.LocRotScale(start.translation.lerp(goal.translation, k), start.to_quaternion().slerp(goal.to_quaternion(), k), None)
    place_hand(eva, "R", m, (-.7, .5, -1), .25 + .55 * min(max((k - .75) * 4, 0), 1))


def pose_part(name, turns):
    pb = eva.pose.bones[name]
    r = pb.bone.matrix_local.to_quaternion()
    q = Quaternion()
    for axis, deg in turns:
        q = Quaternion(axis, rad(deg)) @ q
    pb.rotation_quaternion = r.inverted() @ q @ r


def shield_clip(name, seconds):
    """Only the sun shield moves, so the game can layer this over any other clip."""
    pb = eva.pose.bones["sun_shield"]
    pb.rotation_mode = "QUATERNION"
    eva.animation_data.action = bpy.data.actions.new(name)
    r = pb.bone.matrix_local.to_quaternion()
    for s, deg in ((0, OPEN), (seconds, 0)):
        pb.rotation_quaternion = r.inverted() @ Quaternion((1, 0, 0), rad(deg)) @ r
        pb.keyframe_insert("rotation_quaternion", frame=1 + s * FPS)
    act, slot = eva.animation_data.action, eva.animation_data.action_slot
    track = eva.animation_data.nla_tracks.new()
    track.name = name
    st_ = track.strips.new(name, 1, act)
    if st_.action_slot is None:
        st_.action_slot = slot
    track.mute = True
    eva.animation_data.action = None
    return act, slot


OPEN = -84                                                           # stowed over the crown


def raise_shield(deg=OPEN):
    pb = eva.pose.bones["sun_shield"]
    pb.rotation_mode = "QUATERNION"
    r = pb.bone.matrix_local.to_quaternion()
    pb.rotation_quaternion = r.inverted() @ Quaternion((1, 0, 0), rad(deg)) @ r


clips = dict(float=bake(eva, "EVA_Float", 181, 12, float_pose, False), walk=bake(eva, "EVA_Walk", 73, 2, walk_pose), reach=bake(eva, "EVA_Reach", 97, 4, reach_pose, False), visor=shield_clip("Visor_Close", 1.0))


def check():
    """Boots neither slide nor leave the hull, the pack can push and turn every way, and the face clears the helmet."""
    worst, low = 0, 0
    for t in S:
        for f in range(1, 73):
            show(eva, clips["walk"], f)
            v = ((f - 1) / 72 + (.5 if t == "R" else 0)) % 1
            p = eva.pose.bones[f"foot_{t}"].matrix @ eva.data.bones[f"foot_{t}"].matrix_local.inverted() @ Vector((S[t] * .121, -.045, 0))
            if .02 < v < STANCE - .02:
                worst, low = max(worst, abs(p.y + STRIDE / 2 - STRIDE * v / STANCE + .045)), max(low, abs(p.z))
    print(f"CHECK EVA_Walk: planted foot slides {worst * 1000:.1f} mm, leaves the hull {low * 1000:.1f} mm; hull speed {STRIDE / STANCE / 2.4:.3f} m/s")
    show(eva, clips["float"], 1)
    com = Vector((0, .05, 1.16))
    dg = bpy.context.evaluated_depsgraph_get()
    m = body.evaluated_get(dg).to_mesh()
    tree_ = BVHTree.FromPolygons([v.co for v in m.vertices], [tuple(p.vertices) for p in m.polygons])
    chest = eva.pose.bones["chest"].matrix @ eva.data.bones["chest"].matrix_local.inverted()
    hit = []
    for i, (p, dd) in enumerate(jets, 1):
        q = chest.to_3x3() @ dd
        h = tree_.ray_cast(chest @ (p + Vector((0, 0, SOLE))) + q * .01, q, 3)
        if h[0]:
            hit.append((f"RCS_{i:02d}", round(h[3], 2)))
    print("CHECK exhaust hits", hit)
    control_check([(p + Vector((0, 0, SOLE)) - com, dd) for p, dd in jets], "suit pack")
    keys, least = wearer.data.shape_keys.key_blocks, 9
    basis = np.array([k.co for k in keys[0].data])
    for name in ("Basis", "viseme_aa", "viseme_O", "smile"):
        co = basis if name == "Basis" else np.array([k.co for k in keys[name].data])
        co = co[co[:, 2] > 1.70 + SOLE - .03]
        q = (co - np.array(HC)) / (np.array(HR) - .010)
        gap = ((1 - np.linalg.norm(q, axis=1)) * min(HR)).min()
        least = min(least, gap)
        print(f"CHECK helmet: {name} leaves {gap * 1000:.0f} mm to the shell; lowest point {co[:, 2].min():.3f}")


def shield_up(path):
    """In the file the shield rests where Visor_Close starts, so the face shows until the game plays that clip."""
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    j, blob = json.loads(raw[20:20 + n]), raw[28 + n:]
    a = next(a for a in j["animations"] if a["name"] == "Visor_Close")
    c = next(c for c in a["channels"] if c["target"]["path"] == "rotation")
    acc = j["accessors"][a["samplers"][c["sampler"]]["output"]]
    view_ = j["bufferViews"][acc["bufferView"]]
    q = struct.unpack_from("<4f", blob, view_.get("byteOffset", 0) + acc.get("byteOffset", 0))
    edit_glb(path, lambda j: j["nodes"][c["target"]["node"]].__setitem__("rotation", list(q)))


if __name__ == "__main__":
    check()
    raise_shield()
    pose_rig(eva, {})
    export_rig(eva, "kesh_eva", 181)
    path = os.path.join(HERE, "kesh_eva.glb")
    move(path, path, dict(gesture="restrained", gesture_size=.7, energy=.7, stride=.85, cadence=.85, run_stride=.8, run_cadence=.85, arm_out=21, stance_width=1.15, toe_off=30, seat_height=.50, console_height=1.05,
                          fingers={"thumb_L": .4, "thumb_R": .4}))
    keep_channels("kesh_eva.glb", lambda clip, node: (node == "sun_shield") == (clip == "Visor_Close") or clip in ("Mouth_Talk", "Blink"))
    shield_up(path)
    n = 0
    for o in (body, wearer):
        o.data.calc_loop_triangles()
        n += len(o.data.loop_triangles)
    print("BUILD OK kesh_eva triangles", n, "materials", len(body.data.materials) + 1, "height %.3f" % max(v.co.z for v in body.data.vertices))
    raise_shield()
    want = lambda k: not ONLY or k in ONLY
    if want("22_eva_front") or want("23_eva_back") or (ONLY and any(k.startswith("t_") for k in ONLY)):
        cam = studio()
        lamp("Face", "POINT", .7, (1, .92, .80), (0, -.165, 1.99), shadow_soft_size=.03)
        pose_rig(eva, {**stand(1), "upper_arm_L": [(Y, 12)], "upper_arm_R": [(Y, -12)]})
        raise_shield()
        for name, loc, at, lens in (("22_eva_front", (1.4, -4.7, 1.55), (0, .03, 1.03), 70), ("23_eva_back", (-1.9, 4.5, 1.8), (0, .03, 1.03), 70)):
            if want(name):
                view(cam, OUT, name, loc, at, lens)
        if ONLY and "t_helmet" in ONLY:
            view(cam, OUT, "t_helmet", (.6, -1.35, 1.95), (0, 0, 1.80), 70)
            view(cam, OUT, "t_side", (1.6, -.1, 1.95), (0, 0, 1.80), 70)
        if ONLY and "t_poses" in ONLY:
            show(eva, clips["walk"], 16)
            view(cam, OUT, "t_walk", (4.4, -2.0, 1.3), (0, 0, 1.0), 66)
            show(eva, clips["reach"], 48)
            view(cam, OUT, "t_reach", (3.2, -3.2, 1.7), (0, -.1, 1.1), 62)
            show(eva, clips["float"], 40)
            raise_shield(0)
            view(cam, OUT, "t_float", (2.2, -4.2, 1.7), (0, 0, 1.05), 66)
