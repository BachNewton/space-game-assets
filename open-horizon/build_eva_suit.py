"""Builds the Marowen spacewalk suit on the same body and skeleton as the crew member.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_eva_suit.py [-- options, see kit.py]

Writes marowen_eva.blend, marowen_eva.glb and renders 22 to 24 (24 needs open_horizon.glb).
One extra bone, sun_shield, slides the shield over the clear visor. All clips stay in place.
"""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from marowen import *  # noqa: F403
from marowen_faces import LOOKS, express, give_head, write_tones

reset()
SUITMATS = [material("Suit fabric", (.80, .715, .57), .0, .75), material("Joint bellows", (.33, .225, .13), .0, .80), material("Marigold trim", (.80, .33, .03), .1, .50),
            material("Dark rubber", (.035, .030, .028), .0, .55), material("Clear visor", (.75, .85, .82), .0, .03, alpha=.055), material("Sun shield", (.62, .33, .07), .85, .18),
            material("Suit lamp", (1, .60, .20), .0, .4, glow=2.0)]
CLOTH, JOINT, TRIM, RUBBER, VISOR, SHIELD, LAMP = range(7)
HC, HR = Vector((0, .004, 1.612)), Vector((.178, .187, .187))        # helmet centre and radii; round from the side, so the shield swings clear
EXTRA = {"sun_shield": (HC, HC + Vector((0, -.1, 0)), "head")}
FLOOR = -.030                                                        # the thick soles stand this far below the bare feet


def on_helmet(az, el, k=1.0):
    """Point on the helmet: azimuth 0 faces forward, elevation 0 is level."""
    a, e = rad(az), rad(el)
    return HC + Vector((HR.x * k * math.sin(a) * math.cos(e), -HR.y * k * math.cos(a) * math.cos(e), HR.z * k * math.sin(e)))


def helmet_patch(b, az0, az1, el0, el1, na, ne, k0, k1, mat, bones):

    def f(i, j):
        p = on_helmet(i, j)
        return p, (p - HC).normalized()
    skin_patch(b.bm, f, az0, az1, el0, el1, na, ne, k0, k1, mat)
    b.adopt(bones)
    b.bm.faces.ensure_lookup_table()
    for v in b.owners[-1][0]:
        for q in v.link_faces:
            q.smooth = True


def bellows(b, tag_tube, z0, z1, n, r0, r1):
    return [(z0 + (z1 - z0) * i / (2 * n), (r0 + (r1 - r0) * i / (2 * n)) * (1.06 if i % 2 else .97)) for i in range(2 * n + 1)]


def suit():
    b = Body()
    trunk, chest = ["hips", "spine", "chest"], ["chest"]
    # soft pelvis, bellows waist, hard upper shell
    b.stack([(.790, .150, .125, .004), (.82, .212, .168, .004), (.88, .224, .172, .003), (.945, .216, .163, .002)], CLOTH, ["hips"], sides=24, per=3)
    b.stack([(.935 + .125 * i / 6, .212 * (1.02 if i % 2 else .955), .160 * (1.02 if i % 2 else .955), .002) for i in range(7)], JOINT, trunk, sides=28, per=1)
    b.stack([(1.045, .205, .152, .002), (1.075, .226, .172, .003), (1.16, .238, .186, .004), (1.27, .246, .190, .004), (1.35, .224, .172, .006),
             (1.40, .176, .146, .006), (1.43, .142, .136, .005)], CLOTH, ["spine", "chest"], sides=24, per=3)
    b.stack([(1.050, .222, .168, .003), (1.054, .232, .178, .003), (1.072, .232, .178, .003), (1.076, .222, .168, .003)], TRIM, ["spine", "chest"], sides=32, per=1)
    for z0, z1, r0, r1, mat in ((1.420, 1.450, .150, .152, RUBBER), (1.446, 1.482, .158, .160, TRIM)):                 # neck seal and locking ring
        b.stack([(z0, r0 - .02, r0 - .02, .005), (z0 + .003, r0, r0, .005), (z1 - .003, r1, r1, .005), (z1, r1 - .02, r1 - .02, .005)], mat, ["chest"], sides=32, per=1)
    # chest control unit
    face = lambda x, y, z: T((x, y, z)) @ R(-4, "X")
    b.block(face(0, -.196, 1.20), (.205, .055, .135), JOINT, chest, .012)
    b.block(face(0, -.226, 1.235), (.150, .010, .040), RUBBER, chest, .003)
    for i, x in enumerate((-.050, 0, .050)):
        b.block(face(x, -.233, 1.235), (.034, .006, .022), LAMP, chest, 0)
        b.block(face(x, -.227, 1.170), (.030, .016, .028), TRIM if i == 1 else CLOTH, chest, .004)
    ringm = lambda p, r, t, mat, bones, axis: torus(b, p, r, t, mat, bones, axis)
    ringm((0, -.190, .985), .026, .0065, TRIM, ["hips"], (1, 0, 0))   # tether ring on the waist
    b.block(T((0, -.166, 1.004)), (.050, .030, .026), RUBBER, ["hips"], .004)

    for tag, sx in (("L", 1), ("R", -1)):
        o, d = Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z)), Vector((sx * ARM_DIR.x, 0, ARM_DIR.z))
        up, fore = [f"shoulder_{tag}", f"upper_arm_{tag}"], [f"upper_arm_{tag}", f"forearm_{tag}"]
        b.tube(o, d, [(-.070, .050, .050), (-.040, .080, .078), (0, .086, .082), (.045, .083, .079)], JOINT, up)
        b.tube(o, d, [(.030, .070, .068), (.036, .0855, .0815), (.10, .081, .078), (.185, .073, .071), (.192, .058, .058)], CLOTH, [f"upper_arm_{tag}"])
        b.tube(o, d, [(t, r, r) for t, r in bellows(b, tag, .180, .350, 5, .069, .063)], JOINT, fore, per=1)
        b.tube(o, d, [(.338, .050, .050), (.345, .0665, .0650), (.42, .064, .062), (.488, .058, .056), (.492, .045, .045)], CLOTH, [f"forearm_{tag}"])
        b.tube(o, d, [(.484, .045, .045), (.487, .0635, .0610), (.512, .0635, .0610), (.515, .045, .045)], TRIM, [f"forearm_{tag}"], per=1)      # wrist lock
        b.tube(o, d, [(.508, .050, .046), (.530, .050, .044), (.548, .046, .038)], JOINT, [f"forearm_{tag}", f"hand_{tag}"])
        hand(b, tag, JOINT, fat=1.24)
        if tag == "L":                                               # wrist display on the left forearm
            out = Vector((.766, 0, .643))
            m = Matrix((Vector((0, 1, 0)), d, out)).transposed().to_4x4()
            m.translation = o + d * .43 + out * .062
            b.block(m, (.062, .090, .026), RUBBER, [f"forearm_{tag}"], .005)
            m.translation = o + d * .43 + out * .076
            b.block(m, (.046, .068, .006), LAMP, [f"forearm_{tag}"], 0)
        # legs
        x, leg = sx * .114, [f"thigh_{tag}", f"shin_{tag}"]
        b.stack([(.585, .092, .100, 0), (.60, .100, .108, 0), (.70, .106, .116, .001), (.80, .110, .122, .002), (.875, .100, .114, .002)], CLOTH, [f"thigh_{tag}", "hips"], x=x, sides=22, per=3)
        b.stack([(z, r, r * 1.07, -.002) for z, r in bellows(b, tag, .395, .600, 6, .086, .095)], JOINT, leg, x=x, sides=22, per=1)
        b.block(T((x, -.102, .490)), (.115, .040, .125), CLOTH, [f"shin_{tag}"], .014)                                   # knee guard
        x2 = sx * .118
        b.stack([(.185, .070, .076, .010), (.195, .080, .086, .010), (.30, .088, .095, .006), (.40, .088, .095, .001), (.41, .074, .080, .001)], CLOTH, [f"shin_{tag}"], x=x2, sides=22, per=3)
        b.stack([(.095 + .100 * i / 6, .076 * (1.05 if i % 2 else .95), .084 * (1.05 if i % 2 else .95), .010) for i in range(7)], JOINT, [f"shin_{tag}", f"foot_{tag}"], x=sx * .120, sides=22, per=1)
        foot = [f"foot_{tag}"]
        b.stack([(-.010, .066, .146, -.040), (.02, .072, .150, -.040), (.055, .070, .140, -.034), (.090, .068, .104, -.010), (.120, .070, .080, .008)], CLOTH, foot, x=sx * .120, sides=24, per=3)
        b.stack([(FLOOR, .070, .150, -.040), (FLOOR + .004, .076, .157, -.040), (-.004, .076, .157, -.040), (.002, .070, .150, -.040)], RUBBER, foot, x=sx * .120, sides=28, per=1)   # magnetic sole
        b.stack([(-.002, .070, .150, -.040), (.001, .0775, .1585, -.040), (.011, .0775, .1585, -.040), (.014, .070, .150, -.040)], TRIM, foot, x=sx * .120, sides=28, per=1)
        for z in (.66, .74):                                         # tool loops on the thigh
            torus(b, (sx * .226, -.01, z), .019, .0050, RUBBER, [f"thigh_{tag}"], (1, 0, 0), 10, 6)

    # life-support pack with a small thruster set at its corners
    b.block(T((0, .262, 1.235)), (.360, .150, .500), CLOTH, chest, .032)
    b.block(T((0, .342, 1.300)), (.230, .030, .250), JOINT, chest, .012)
    b.block(T((0, .340, 1.075)), (.230, .026, .060), TRIM, chest, .008)
    for z in (1.40, 1.36, 1.32):                                     # heat fins
        b.block(T((0, .362, z)), (.180, .014, .014), CLOTH, chest, .003)
    b.block(T((0, .185, 1.24)), (.27, .06, .40), RUBBER, chest, .01)
    for sx in (-1, 1):
        for z in (1.02, 1.47):
            q = Vector((sx * PODX, PODY, z + (.075 if z > 1.2 else -.03)))
            rod(b.bm, (sx * .15, PODY, z - (.03 if z > 1.2 else -.03)), q, .017, RUBBER, 8)
            turned(b.bm, q - Vector((0, 0, .042)), q + Vector((0, 0, .042)), ((0, .024), (.2, .036), (.8, .036), (1, .024)), CLOTH, 12)
            for dd in jet_dirs(sx, z > 1.2):
                p = q + dd * .030
                turned(b.bm, p, p + dd * .040, ((0, .009), (.4, .011), (1, .019)), JOINT, 8, RUBBER)
                jets.append((q + dd * .070, dd))
            b.adopt(chest)

    # helmet: hard shell with a wide visor, sliding sun shield, lamps
    H = ["head"]
    for az0, az1, el0, el1, na, ne in ((82, 278, -48, 88, 18, 11), (-82, 82, 50, 88, 14, 4), (-82, 82, -48, -36, 14, 2)):
        helmet_patch(b, az0, az1, el0, el1, na, ne, -.012, 0, CLOTH, H)
    helmet_patch(b, -84, 84, -38, 52, 18, 9, -.010, -.004, VISOR, H)
    for az0, az1, el0, el1, na, ne in ((-86, 86, 49, 54, 18, 1), (-86, 86, -40, -35, 18, 1), (-87, -81, -40, 54, 1, 10), (81, 87, -40, 54, 1, 10)):
        helmet_patch(b, az0, az1, el0, el1, na, ne, -.004, .008, TRIM, H)
    b.blob(HC + Vector((0, 0, HR.z * .985)), (.045, .045, .010), CLOTH, H)
    helmet_patch(b, -78, 78, -34, 49, 18, 9, .012, .018, SHIELD, ["sun_shield"])
    helmet_patch(b, -78, 78, -36, -32, 18, 1, .010, .026, TRIM, ["sun_shield"])
    for sx in (-1, 1):                                               # shield pivots double as lamp housings
        c = HC + Vector((sx * (HR.x + .004), 0, .005))
        turned(b.bm, c, c + Vector((sx * .030, 0, 0)), ((0, .040), (.7, .040), (1, .030)), JOINT, 16)
        l = HC + Vector((sx * .185, -.052, .066))
        turned(b.bm, l + Vector((0, .050, 0)), l + Vector((0, -.028, 0)), ((0, .012), (.3, .026), (1, .029)), CLOTH, 12)
        turned(b.bm, l + Vector((0, -.022, 0)), l + Vector((0, -.032, 0)), ((0, .024), (1, .018)), LAMP, 12)
        b.adopt(H)
    return b


PODX, PODY = .300, .300
jets = []


def jet_dirs(sx, upper):
    """Exhaust directions for one corner: sideways, up or down, back, and forward past the shoulder or hip."""
    out = rad(8 if upper else 34)
    return [Vector((sx, 0, 0)), Vector((0, 0, 1 if upper else -1)), Vector((0, 1, 0)), Vector((sx * math.sin(out), -math.cos(out), 0))]


def torus(b, p, r, t, mat, bones, axis, n=16, m=8):
    ring(b.bm, p, axis, [(t * math.sin(2 * math.pi * k / m), r + t * math.cos(2 * math.pi * k / m)) for k in range(m)], mat, n)
    b.adopt(bones)


# ---------------------------------------------------------------- clips
ANKLE = {t: BONES[f"foot_{t}"][0].copy() for t in "LR"}
S = {"L": 1, "R": -1}


def float_pose(u):
    """Weightless: limbs drift around a loose half-crouch."""
    w = lambda k, p=0: math.sin(2 * math.pi * (k * u + p))
    p = {"spine": [(X, 5 + 1.5 * w(1))], "chest": [(X, 3), (Z, 3 * w(1, .2))], "head": [(X, -9 - 2 * w(1)), (Z, 7 * w(1, .1))]}
    for t, s in S.items():
        q = .0 if s > 0 else .35
        p[f"upper_arm_{t}"] = [(Y, s * (-2 + 5 * w(1, q))), (X, -34 + 5 * w(1, q + .2))]
        p[f"forearm_{t}"] = [(X, -38 + 6 * w(1, q + .4)), (Z, -s * 14)]
        p[f"fingers_{t}"] = [(Y, s * 24)]
        p[f"thigh_{t}"] = [(X, -26 - (6 if s > 0 else -4) + 5 * w(1, q + .1)), (Y, -s * 6)]
        p[f"shin_{t}"] = [(X, 40 + 5 * w(1, q + .3))]
        p[f"foot_{t}"] = [(X, 18)]
    pose_rig(eva, p, (.012 * w(1), 0, .02 + .015 * w(1, .25)))


STRIDE, STANCE = .40, .62                                            # metres on the hull per planted foot, share of the cycle planted


def walk_pose(u):
    """Magnetic boots: one sole is always flat and moving back at a steady speed; the other peels off, swings low and clamps down."""
    c = lambda k, p=0: math.cos(2 * math.pi * (k * u + p))
    p = {"spine": [(X, 7)], "chest": [(X, 3), (Z, 4 * c(1))], "head": [(X, -7), (Z, -3 * c(1))]}
    for t, s in S.items():
        p[f"upper_arm_{t}"] = [(Y, s * 6), (X, -20 - s * 11 * c(1))]
        p[f"forearm_{t}"] = [(X, -34), (Z, -s * 8)]
        p[f"fingers_{t}"] = [(Y, s * 20)]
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
    rest = {pb.name: pb.rotation_quaternion.copy() for pb in eva.pose.bones}
    base = eva.pose.bones["hips"].location.copy()
    p = {"spine": [(X, 5 + 7 * k)], "chest": [(X, 3 + 4 * k), (Z, 14 * k)], "head": [(X, -9 - 8 * k), (Z, -6 * k)]}
    for n in ("spine", "chest", "head"):
        pose_part(n, p[n])
    bpy.context.view_layer.update()
    start = eva.pose.bones["hand_R"].matrix @ eva.data.bones["hand_R"].matrix_local.inverted() @ palm("R")
    goal = T((-.30, -.50, 1.42)) @ R(74, "Y")
    m = Matrix.LocRotScale(start.translation.lerp(goal.translation, k), start.to_quaternion().slerp(goal.to_quaternion(), k), None)
    place_hand(eva, "R", m, (-.7, .5, -1), 24 + 56 * min(max((k - .75) * 4, 0), 1))
    del rest, base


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


eva, body = suit().build("MarowenEVA", SUITMATS, 40, EXTRA)
wearer = give_head(eva, None, "clay", LOOKS[3][1], clips=True)
for tag in "LR":
    attach(eva, f"Hand_{tag}", f"hand_{tag}", palm(tag))
    m = Vector((S[tag], -1, 0)).to_track_quat("-Y", "Z").to_matrix().to_4x4()
    m.translation = HC + Vector((S[tag] * .185, -.085, .066))
    m = T(m.translation)
    attach(eva, f"Lamp_{tag}", "head", m)
attach(eva, "Tether", "hips", T((0, -.216, .985)))
for i, (p, d) in enumerate(jets, 1):
    attach(eva, f"RCS_{i:02d}", "chest", T(p) @ d.to_track_quat("-Y", "Z").to_matrix().to_4x4())
convex("Collision_Suit", eva, [Vector((.33 * math.cos(rad(a)) * k, .06 + .36 * math.sin(rad(a)) * k, z)) for a in range(0, 360, 30)
                               for z, k in ((FLOOR, .55), (.18, 1), (1.55, 1), (1.72, .75), (1.83, .3))])
clips = dict(float=bake(eva, "EVA_Float", 181, 12, float_pose, False), walk=bake(eva, "EVA_Walk", 73, 2, walk_pose), reach=bake(eva, "EVA_Reach", 97, 4, reach_pose, False),
             visor=shield_clip("Visor_Close", 1.0))


def split_clips(path):
    """The game blends Visor_Close over any body clip, so it holds only the sun shield and the body clips leave that bone out."""
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    g, rest = json.loads(raw[20:20 + n]), raw[20 + n:]
    for a in g["animations"]:
        visor = a["name"] == "Visor_Close"
        a["channels"] = [c for c in a["channels"] if (g["nodes"][c["target"]["node"]]["name"] == "sun_shield") == visor]
        used = sorted({c["sampler"] for c in a["channels"]})
        a["samplers"] = [a["samplers"][i] for i in used]
        for c in a["channels"]:
            c["sampler"] = used.index(c["sampler"])
    text = json.dumps(g, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 20 + len(text) + len(rest)) + struct.pack("<II", len(text), 0x4E4F534A) + text + rest)


def check_helmet():
    """Room between the head, in every mouth shape and expression, and the inside of helmet and visor."""
    worst = (9, "")
    for k in wearer.data.shape_keys.key_blocks:
        for p in k.data:
            if p.co.z > 1.485:
                q = Vector([(p.co[i] - HC[i]) / HR[i] for i in range(3)])
                worst = min(worst, ((1 - .012 / min(HR) - q.length) * (p.co - HC).length / max(q.length, 1e-6), k.name))
    print(f"CHECK helmet: the head stays {worst[0] * 1000:.0f} mm inside at the closest ({worst[1]})")


def check():
    """Magnetic boots: the planted sole must neither slide against the hull nor leave it."""
    worst, low, deps = 0, 0, None
    for t in "LR":
        track = []
        for f in range(1, 73):
            show(eva, clips["walk"], f)
            v = ((f - 1) / 72 + (.5 if t == "R" else 0)) % 1
            p = eva.pose.bones[f"foot_{t}"].matrix @ eva.data.bones[f"foot_{t}"].matrix_local.inverted() @ Vector((S[t] * .12, -.04, FLOOR))
            if .02 < v < STANCE - .02:
                want = -STRIDE / 2 + STRIDE * v / STANCE - .04 - 0
                track.append((abs(p.y - want), abs(p.z - FLOOR)))
        worst, low = max(worst, max(a for a, _ in track)), max(low, max(b for _, b in track))
    print(f"CHECK EVA_Walk: planted foot slides {worst * 1000:.1f} mm, leaves the hull {low * 1000:.1f} mm; hull speed {STRIDE / STANCE / 2.4:.3f} m/s")
    show(eva, clips["float"], 1)
    com = Vector((0, .06, 1.02))
    rows = []
    tree_, _ = solid([body])
    hit = []
    chest = eva.pose.bones["chest"].matrix @ eva.data.bones["chest"].matrix_local.inverted()
    for i, (p, d) in enumerate(jets, 1):
        f = -d
        rows.append((*f, *((p - com) / .4).cross(f)))
        h = tree_.ray_cast(chest @ p + (chest.to_3x3() @ d) * .01, chest.to_3x3() @ d, 3)
        if h[0]:
            hit.append((f"RCS_{i:02d}", round(h[3], 2)))
    A = np.array(rows).T
    left = []
    for axis in range(6):
        for s in (1, -1):
            want, x = np.eye(6)[axis] * s, np.zeros(len(jets))
            L = np.linalg.norm(A, 2) ** 2
            for _ in range(4000):
                x = np.maximum(0, x - A.T @ (A @ x - want) / L)
            left.append(np.linalg.norm(A @ x - want))
    print(f"CHECK thruster pack: {len(jets)} jets, largest control error over 12 directions {max(left):.3f}, exhaust hits {hit}")


if __name__ == "__main__":
    check()
    check_helmet()
    eva.animation_data.action = None
    pose_rig(eva, {})
    raise_shield()
    for t in eva.animation_data.nla_tracks:
        t.mute = False
    export_rig(eva, "marowen_eva", 181)
    write_tones("marowen_eva")
    split_clips(os.path.join(HERE, "marowen_eva.glb"))
    fix_rest(os.path.join(HERE, "marowen_eva.glb"), ())
    print("BUILD OK marowen_eva triangles:", sum(len(p.vertices) - 2 for o in (body, wearer) for p in o.data.polygons), "height %.2f" % (max(v.co.z for v in body.data.vertices) - FLOOR))
    st = lounge()
    pose_rig(eva, {**stand(1), "upper_arm_L": [(Y, 10)], "upper_arm_R": [(Y, -10)]})
    raise_shield()
    eva.location.z = -FLOOR
    st.lamp("POINT", 1.2, (1, .85, .65), (0, -.15, 1.74 - FLOOR), .05)
    portrait(st, "22_eva_front", (1.35, -4.2, 1.45), (0, 0, .92), 66, (900, 1200))
    portrait(st, "23_eva_back", (-1.75, 4.0, 1.75), (0, 0, .92), 66, (900, 1200))
    if "close" in OPT:
        express(eva, viseme_aa=1)
        for i, at in enumerate(((.45, -1.3, 1.75), (1.35, -.1, 1.7), (.3, -1.2, 1.35))):
            portrait(st, f"c14_helmet_{i}", at, (0, 0, 1.6), 70, (1000, 1000))
        express(eva)
        show(eva, clips["walk"], 16)
        portrait(st, "c15_evawalk", (4, -2.0, 1.2), (0, 0, .9), 62, (900, 1200))
        show(eva, clips["reach"], 48)
        raise_shield(0)
        portrait(st, "c16_reach", (2.6, -3.0, 1.6), (0, -.1, 1.0), 60, (900, 1200))
    if "views" not in OPT or "24_eva_spacewalk" in OPT["views"]:
        for o in st.col.objects:
            o.hide_render = True
        bpy.data.collections.remove(st.col)
        _, ship = bring("open_horizon", held=("Airlock_01_Open", "FTL_Charge"))
        sp = Stage()
        sp.space_light()
        door = ship["Airlock_01"].matrix_world.translation
        eva.location = 0, 0, 0
        show(eva, clips["float"], 55)
        raise_shield()
        eva.matrix_world = T(door + Vector((2.35, -.75, -.25))) @ R(38, "Z") @ R(-8, "X")
        for x, e in ((4.6, 60), (2.0, 20)):
            sp.lamp("POINT", e, (1, .84, .62), (x, door.y, door.z + 1.9), .25)
        fill = sp.lamp("AREA", 260, (.80, .88, 1), door + Vector((8, -8, 3)), 4)
        fill.rotation_euler = Vector((-6, 8, -3)).to_track_quat("-Z", "Y").to_euler()
        sp.shoot("24_eva_spacewalk", door + Vector((6.6, -5.4, 2.3)), door + Vector((.9, .2, .75)), 40)
        for o in ship.values():
            bpy.data.objects.remove(o)
    eva.matrix_world = Matrix()
    show(eva, clips["float"], 1)
    save("marowen_eva")
