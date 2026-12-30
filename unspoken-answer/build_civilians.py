"""Builds three Selvane civilians: a station resident, a townsperson of Undertone and an elder.

Run:  python ../tools/run_blender.py build_civilians.py            (after build_character.py)
Then: python ../tools/run_blender.py ../tools/movement.py civilians/<name>.glb civilians/<name>.glb civilians/<name>.json

Writes civilians/selvane_<name>.glb, civilians/selvane_civilians.blend, the movement settings and picture 60.
Same skeleton, hands and kind of head as the crew; their own build, features, hair, skin tone and clothes. No uniform, rank or emblem.
"""
import json
import os
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "build_character.py"), encoding="utf8") as f:
    exec(f.read().split("# ======================== SHARED END")[0])
OUT = os.path.join(HERE, "civilians")
os.makedirs(OUT, exist_ok=True)
STANDARD = {n: (h.copy(), t.copy(), p) for n, (h, t, p) in BONES.items()}
# torso sections: z, half width, half depth, y centre
CHEST = [(1.32, .160, .115, -.002), (1.40, .160, .106, .002), (1.445, .136, .088, .008), (1.485, .080, .068, .012), (1.51, .056, .058, .012)]
PEOPLE = {
    # keeps the night kitchen and stores at Quiet Address: soft wrapped tunic, rolled sleeves, a long work apron
    "resident": dict(tall=.965, tone="ash", face=dict(width=.074, jaw=.56, nose=dict(wide=9), mouth=dict(smile=.9), brows=dict(tilt=2), eyes=dict(h=.0138), hair=dict(front=42, thick=.012, bun=.024, bun_el=16), signs=[dict(kind="patch", mat="dark2", area=(-44, -8, -14, 10), n=3, mirror=False)]), hem=.72,
                     torso=[(.72, .192, .150, .004), (.86, .182, .142, .002), (.97, .172, .134, 0), (1.06, .160, .122, -.002), (1.12, .156, .116, -.002), (1.22, .158, .116, -.002)] + CHEST,
                     cloth=(.150, .098, .112), second=(.240, .215, .205), legs=(.058, .045, .066), shoe=(.075, .050, .055),
                     moves=dict(stride=.95, cadence=1.0, bounce=.9, sway=1.0, arm_swing=.9, energy=.9, gesture="open", gesture_size=.8, stance_width=.95, elbow=18)),
    # runs the tram sheds of the capital, outdoors on an icy coast: quilted coat, thick scarf, heavy boots
    "townsperson": dict(tall=1.03, tone="teal", face=dict(width=.0755, height=.115, jaw=.60, nose=dict(size=.0150, wide=9), brows=dict(thick=1.8, tilt=4), hair=dict(front=50, thick=.007), signs=[dict(kind="patch", mat="dark2", area=(10, 52, -4, 18), n=2.5, mirror=False)]), hem=.64,
                        torso=[(.64, .208, .172, .004), (.76, .206, .168, .004), (.86, .200, .162, .002), (.97, .192, .152, 0), (1.06, .182, .142, -.002), (1.12, .178, .136, -.002),
                               (1.22, .182, .136, -.002), (1.32, .182, .134, 0), (1.40, .174, .122, .002), (1.445, .146, .100, .008), (1.485, .086, .076, .012), (1.51, .060, .064, .012)],
                        cloth=(.130, .036, .050), second=(.300, .270, .250), legs=(.050, .050, .070), shoe=(.030, .022, .022),
                        moves=dict(stride=1.05, cadence=1.0, bounce=1.0, sway=1.1, arm_swing=1.0, energy=1.0, gesture="broad", gesture_size=.8, stance_width=1.1, elbow=18, arm_out=10)),
    # once taught listening, now minds a neighborhood reading room: long felt robe under a wide shawl
    "elder": dict(tall=.945, tone="dusk", hair=(.80, .80, .83), face=dict(width=.069, jaw=.47, nose=dict(size=.0148), brows=dict(el=18, thick=1.1, arch=1.2, tilt=0), eyes=dict(h=.0118), hair=dict(front=52, temple=44, thick=.006, bun=.021, bun_el=-14), signs=[dict(kind="patch", mat="dark2", area=(-50, -12, -2, 17), n=2, mirror=False)]), hem=.56,
                  torso=[(.56, .198, .158, .010), (.70, .194, .156, .010), (.86, .186, .154, .004), (.97, .182, .152, -.004), (1.06, .174, .146, -.008), (1.12, .166, .136, -.006),
                         (1.22, .160, .124, -.002)] + CHEST,
                  cloth=(.066, .056, .092), second=(.185, .120, .165), legs=(.045, .038, .056), shoe=(.060, .045, .050),
                  moves=dict(stride=.80, cadence=.85, bounce=.7, sway=.8, arm_swing=.6, energy=.4, gesture="restrained", gesture_size=.8, stoop=9, head_pitch=2, lean=2,
                             run_stride=.85, run_cadence=.9, foot_lift=.8, turn_deg=50, toe_off=36, elbow=24)),
}
SKIN, CLOTH_, SECOND, LEGS, SHOE, TRIM = range(6)
TRUNK = ["hips", "spine", "chest", "thigh_L", "thigh_R"]


def person(name, p):
    k = p["tall"]
    BONES.update({n: (h.copy(), t.copy(), q) for n, (h, t, q) in STANDARD.items()})
    mats = [pmaterial(f"{name} {n}", c, m, r) for n, c, m, r in (("skin", skin_of(p["tone"]), 0, .6), ("cloth", p["cloth"], 0, .88), ("second cloth", p["second"], 0, .9),
            ("trousers", p["legs"], 0, .85), ("shoes", p["shoe"], 0, .6), ("fasteners", (.40, .39, .43), .9, .4))]
    b, torso, hem = Body(mats), p["torso"], p["hem"]
    b.stack(torso, CLOTH_, TRUNK, sides=44, per=4)

    def patch(zs, a0, a1, grow, mat, bones, n=24, z_of=None, thick=.007):
        """A closed piece of cloth lying on the torso between two angles (degrees; 270 is the front)."""
        z_of = z_of or (lambda z, u: z)
        rows = []
        for z in zs:
            grow_ = grow if z < 1.44 else lerp(grow, .001, min((z - 1.44) / .055, 1))      # tucks in under the collar
            at_ = [(math.radians(lerp(a0, a1, i / n)), z_of(z, i / n)) for i in range(n + 1)]
            rows.append([surf(torso, zz, a, grow_) for a, zz in at_] + [surf(torso, zz, a, grow_ - thick) for a, zz in at_[::-1]])
        b.loops(rows, mat, bones)

    steps = lambda z0, z1, n: [lerp(z0, z1, i / n) for i in range(n + 1)]
    bare = .30 if name == "resident" else .99                                 # sleeves rolled to below the elbow
    for tag, sx in (("L", 1), ("R", -1)):
        d, o = side(ARM_DIR, sx), side(SHOULDER, sx)
        fat = dict(resident=.004, townsperson=.012, elder=.009)[name]
        arm = [(-.048, .020, .018), (-.030, .040, .034), (0, .051, .045), (.05, .052, .047), (.14, .046, .043), (.24, .041, .040), (.29, .040, .039), (.35, .041, .038), (.47, .034, .032), (.555, .031, .028)]
        ab = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
        if name == "resident":                       # forearm in skin, sleeve turned back at the elbow
            b.tube(o, d, [(.33, .030, .029), (.40, .031, .029), (.47, .027, .025), (.555, .022, .019)], SKIN, [f"forearm_{tag}"], per=3)
            b.tube(o, d, [(t, r + fat, s + fat) for t, r, s in arm if t < .33] + [(.350, .043, .041)], CLOTH_, ab, per=4)
            b.tube(o, d, [(.325, .046, .044), (.330, .051, .049), (.366, .051, .049), (.371, .045, .043)], SECOND, [f"forearm_{tag}"], per=1)
        else:
            wide = .016 if name == "elder" else 0    # the elder's sleeves open toward the wrist
            b.tube(o, d, [(t, r + fat + wide * max(t - .30, 0) * 3.4, s + fat + wide * max(t - .30, 0) * 3.4) for t, r, s in arm], CLOTH_, ab, per=4)
            r_ = .031 + fat + wide * .9
            b.tube(o, d, [(.520, r_ + .001, r_ - .002), (.524, r_ + .006, r_ + .003), (.558, r_ + .005, r_ + .002), (.562, r_ - .003, r_ - .006)], SECOND, [f"forearm_{tag}"], per=1)
        if name == "townsperson":                    # quilting
            for t in (.10, .20, .38, .46):
                q = at_z([(a, c + fat, e + fat, 0) for a, c, e in arm], t)
                b.tube(o, d, [(t - .009, q[1] - .002, q[2] - .002), (t, q[1] + .0055, q[2] + .0055), (t + .009, q[1] - .002, q[2] - .002)], CLOTH_, ab, per=1)
        selvane_hand(b, tag, sx, SKIN)
        leg = [f"thigh_{tag}", f"shin_{tag}"]
        g = dict(resident=.004, townsperson=.004, elder=.008)[name]
        low = .10 if name != "townsperson" else .27
        loose = .010 if name != "townsperson" else 0
        b.stack([(low, .044 + g + loose, .050 + g + loose, .010), (.27, .044 + g + loose * .6, .050 + g + loose * .6, .010), (.40, .052 + g, .057 + g, .004), (.51, .053 + g, .058 + g, -.002),
                 (.65, .061 + g * .5, .068 + g * .5, 0), (.80, .066, .080, .002), (.95, .050, .078, .002)], LEGS, leg, x=sx * .092, sides=24, per=4)
        shoe = [(0, .041, .118, -.043), (.012, .044, .123, -.043), (.030, .044, .122, -.042), (.055, .042, .106, -.032), (.080, .040, .078, -.012), (.110, .041, .056, .008), (.150, .042, .048, .012)]
        if name == "townsperson":
            shoe = [(0, .050, .126, -.043), (.018, .052, .130, -.043), (.036, .050, .127, -.042), (.060, .047, .110, -.032), (.085, .046, .082, -.012), (.115, .047, .062, .008), (.190, .050, .056, .012), (.27, .058, .064, .009), (.315, .061, .067, .006)]
            b.stack([(.300, .060, .066, .007), (.305, .070, .076, .007), (.345, .070, .076, .006), (.350, .060, .066, .006)], SECOND, [f"shin_{tag}"], x=sx * .098, sides=28, per=1)
        b.stack(shoe, SHOE, [f"shin_{tag}", f"foot_{tag}"], x=sx * .098, sides=28)

    if name == "resident":
        # lapped front edge, then the apron: a bib and skirt with two pockets, a waist tie and neck straps
        patch(steps(.735, 1.47, 20), 236, 244, .006, SECOND, TRUNK, 3, lambda z, u: z)
        patch(steps(.735, 1.05, 10), 212, 328, .013, SECOND, TRUNK, 26)
        patch(steps(1.05, 1.335, 8), 240, 300, .013, SECOND, TRUNK, 16)
        b.stack([(1.035, .163, .125, -.002), (1.037, .176, .138, -.002), (1.070, .173, .136, -.002), (1.072, .158, .121, -.002)], SHOE, ["hips", "spine"], sides=44, per=1)
        for a0, a1 in ((226, 256), (284, 314)):
            patch(steps(.83, .945, 4), a0, a1, .021, CLOTH_, TRUNK, 8)
        for a in (246, 294):                         # a halter strap on each side, up under the collar
            patch(steps(1.32, 1.497, 10), a - 4, a + 4, .014, SECOND, ["chest"], 3)
        collar = [(0, .004), (.6, .010), (1, .010), (1, .003), (.3, .0)]
        tall_, wide_ = .022, .052
    elif name == "townsperson":
        for z in (.70, .78, .86, .94, 1.02, 1.10, 1.18, 1.26, 1.34):         # quilted bands
            q = at_z(torso, z)
            b.stack([(z - .012, q[1] - .002, q[2] - .002, q[3]), (z, q[1] + .0065, q[2] + .0065, q[3]), (z + .012, q[1] - .002, q[2] - .002, q[3])], CLOTH_, TRUNK, sides=44, per=1)
        patch(steps(.655, 1.497, 22), 258, 272, .013, SECOND, TRUNK, 4)       # storm flap with toggles
        for z in (.76, .90, 1.04, 1.18, 1.32):
            c = surf(torso, z, math.radians(273), .016)
            b.tube(c - X * .022, X, [(0, .004, .004), (.004, .007, .007), (.040, .007, .007), (.044, .004, .004)], TRIM, TRUNK, wide=Z, sides=10, per=1)
        for a0, a1 in ((212, 240), (290, 318)):
            patch(steps(.80, .96, 4), a0, a1, .012, SECOND, TRUNK, 8)
        loops = []                                   # thick scarf wound twice, one end hanging
        for j in range(13):
            t = 2 * math.pi * j / 12
            loops.append([Vector(((.076 + .024 * math.cos(t)) * math.cos(a), .008 + (.080 + .024 * math.cos(t)) * math.sin(a), 1.520 + .036 * math.sin(t) + .010 * math.sin(2 * a + .6)))
                          for a in (2 * math.pi * i / 40 for i in range(40))])
        b.loops(loops, SECOND, ["chest", "neck"], cap=False)
        patch(steps(1.24, 1.50, 8), 284, 304, .020, SECOND, ["chest", "spine"], 6, None, .014)
        collar, tall_, wide_ = [(0, .004), (.6, .008), (1, .008), (1, .002), (.3, .0)], .030, .058
    else:
        patch(steps(.575, 1.46, 22), 252, 262, .008, SECOND, TRUNK, 4)       # robe edge
        b.stack([(1.005, .180, .152, -.006), (1.007, .188, .160, -.006), (1.052, .184, .157, -.007), (1.054, .172, .145, -.007)], SECOND, ["hips", "spine"], sides=44, per=1)
        # shawl: a folded cloth round the neck, deep in front and behind, cut high at the sides so the arms move free of it
        rows, n = [], 56
        ring_ = [2 * math.pi * i / n for i in range(n)]
        hem_z = lambda a: 1.494 - (.178 + .030 * math.cos(a)) * abs(math.sin(a)) ** 2.4
        for u in steps(0, 1, 9):
            rows.append([surf(torso, lerp(1.508, hem_z(a), u), a, .012 + .010 * math.sin(math.pi * min(u * 1.4, 1) / 2)) for a in ring_])
        under = [[surf(torso, lerp(1.508, hem_z(a), u), a, .003) for a in ring_] for u in (1, .6, .2)]
        b.loops([[surf(torso, 1.500, a, -.012) for a in ring_]] + rows + under, SECOND, ["chest"], cap=False)
        c = surf(torso, 1.415, math.radians(250), .024)
        b.blob(c, (.016, .007, .016), TRIM, ["chest"], u=16, v=8)
        collar, tall_, wide_ = [(0, .004), (.6, .008), (1, .008), (1, .002), (.3, .0)], .040, .056
    loops = []
    for h, g in collar:
        loops.append([Vector(((wide_ + g) * math.cos(a), .010 + (wide_ + g) * 1.06 * math.sin(a), lerp(1.485, 1.500 + tall_, h))) for a in (2 * math.pi * i / 40 for i in range(40))])
    b.loops(loops, SECOND if name != "elder" else CLOTH_, ["chest", "neck"], cap=False)

    def skirt(co, bones, w):
        if "thigh_L" in bones and "hips" in bones:
            pull = min(max((.95 - co.z) / .22, 0), 1) * (.9 if co.y < 0 else .55)
            for n in ("thigh_L", "thigh_R"):
                w[n] *= pull

    # weights are worked out at the standard height, then the whole person is scaled
    rig = make_rig(f"Selvane_{name}_Rig")
    body = b.skin(f"Selvane_{name}", rig, skirt)
    face = selvane_face(rig, p["tone"], p["face"], f"Selvane_{name}_Head", hair=p.get("hair"))
    for part in (body, face):
        part.data.transform(Matrix.Scale(k, 4), shape_keys=True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for eb in rig.data.edit_bones:
        eb.head, eb.tail = eb.head * k, eb.tail * k
    bpy.ops.object.mode_set(mode="OBJECT")
    hands = []
    for tag, sx in (("L", 1), ("R", -1)):
        d, o = side(ARM_DIR, sx), side(SHOULDER, sx)
        m = Matrix(((-d).cross(-Y), -d, -Y)).transposed().to_4x4()
        m.translation = (o + d * .640 + Vector((-sx * .766, 0, -.643)) * .034) * k
        hands.append(bone_empty(rig, f"Hand_{tag}", f"hand_{tag}", m))
    for o in hands:                                  # game file names stay plain, also when three people share a scene
        o.name = o.name.split(".")[0]
    names, parts = {}, []
    for o, n in ((rig, "SelvaneRig"), (body, f"Selvane{name.title()}"), (face, "SelvaneHead"), (hands[0], "Hand_L"), (hands[1], "Hand_R")):
        names[o] = o.name
        o.name = n
        parts.append(o)
    export_character(os.path.join("civilians", f"selvane_{name}.glb"), parts, rig)
    export_tones(os.path.join("civilians", f"selvane_{name}.glb"))
    for o in names:
        o.name = f"{name}_{o.name}"
    with open(os.path.join(OUT, f"selvane_{name}.json"), "w", encoding="utf8") as f:
        json.dump({**p["moves"], "hem_fix": .9, "seat_height": .43}, f, indent=1)
    v = np.array([c.co for q in (body, face) for c in q.data.vertices])
    print("CIVILIAN", name, "tris", triangles((body, face)), "height", round(float(np.ptp(v[:, 2])), 3), "lowest", round(float(v[:, 2].min()), 4), "materials", len(body.data.materials) + 1)
    return rig


rigs = {n: person(n, p) for n, p in PEOPLE.items()}
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "selvane_civilians.blend"))

# ================================================================ the family portrait, beside one of the crew
with bpy.data.libraries.load(os.path.join(HERE, "selvane_crew.blend")) as (src, dst):
    dst.objects = [n for n in src.objects if n in ("SelvaneRig", "SelvaneCrew", "SelvaneHead", "RankBar_1", "RankBar_2", "RankBar_3")]
for o in dst.objects:
    scene.collection.objects.link(o)
crew = next(o for o in dst.objects if o.type == "ARMATURE")
crew.animation_data.action = None
cam = studio((1600, 900))
pose(rigs["resident"], merged(stand(1, 8), forearm_L=[(X, -70), (Z, -18)], forearm_R=[(X, -74), (Z, 18)], upper_arm_L=[(Y, 32), (X, -8)], upper_arm_R=[(Y, -32), (X, -8)]))
pose(rigs["townsperson"], merged(stand(0, -10), upper_arm_R=[(Y, -26)], forearm_R=[(X, -26)]))
pose(rigs["elder"], merged(stand(0, 6), chest=[(X, 7)], forearm_L=[(X, -66), (Z, -30)], forearm_R=[(X, -66), (Z, 30)], upper_arm_L=[(Y, 28), (X, -4)], upper_arm_R=[(Y, -28), (X, -4)]))
pose(crew, stand(0, -6))
for rig, x, turn in ((crew, -1.32, 10), (rigs["resident"], -.44, 4), (rigs["townsperson"], .46, -4), (rigs["elder"], 1.32, -10)):
    rig.matrix_world = Matrix.Translation((x, 0, 0)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
bpy.context.view_layer.update()
picture(cam, "60_civilians", (0, -6.9, 1.25), (0, 0, .945), 66)
for n, rig in rigs.items():                          # close looks for checking only
    x = rig.matrix_world.translation.x
    scene.render.resolution_x, scene.render.resolution_y = 900, 1200
    picture(cam, f"test_civ_{n}", (x + .5, -3.4, 1.35), (x, 0, .90), 58)
print("BUILD OK")
