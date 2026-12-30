"""Builds the Selvane spacewalk suit on the crew member's own skeleton and head.

Run:  python ../tools/run_blender.py build_eva_suit.py [view names]      (after build_ship.py)

Writes selvane_eva.blend, selvane_eva.glb and renders 22 to 24. Metres, feet on the origin, facing -Y.
The helmet is a barrel turned about its ear-to-ear axis, so the sun shield can slide round it on two hubs.
"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "build_ship.py"), encoding="utf8") as f:
    exec(f.read().split("# ======================== KIT END")[0])
SELVANE_GUEST = True
with open(os.path.join(HERE, "build_character.py"), encoding="utf8") as f:
    exec(f.read().split("# ======================== SHARED END")[0])

HUB = Vector((0, .004, 1.690))               # helmet axis
BONES["sunshield"] = (HUB - X * .10, HUB + X * .10, "head")
SUIT = [pmaterial("Dark glass", (.004, .003, .006), 0, .12), pmaterial("Suit black violet", (.030, .023, .044), 0, .75), pmaterial("Suit plum shell", (.105, .040, .098), .25, .45), pmaterial("Dull silver", (.40, .39, .43), .92, .36),
        pmaterial("Guide light", (1.0, .07, .36), 0, .5, 1.8), pmaterial("Clear visor", (.30, .24, .34), 0, .05, 0, .05), pmaterial("Sun shield", (.20, .035, .10), .9, .16)]
EYE, CLOTH_, SHELL, METAL, GLOW, CLEAR, SHADE_ = range(7)
b = Body(SUIT)

# ---------------------------------------------------------------- helmet
PROFILE = [(-.146, .092), (-.138, .128), (-.108, .156), (-.060, .168), (0, .171), (.060, .168), (.108, .156), (.138, .128), (.146, .092)]    # x, radius


def barrel(angles, grow, mat, bones, thick=.004):
    """Part of the helmet barrel between two angles; 0 looks forward (-Y), 90 is straight up."""
    n = max(2, round((angles[1] - angles[0]) / 12))
    at = lambda x, r, a: HUB + Vector((x, -r * math.cos(a), r * math.sin(a)))
    loops = []
    for i in range(n + 1):
        a = math.radians(lerp(*angles, i / n))
        loops.append([at(x, r + grow, a) for x, r in PROFILE] + [at(x * .985, r + grow - thick, a) for x, r in PROFILE[::-1]])
    b.loops(loops, mat, bones, smooth=mat in (CLEAR, SHADE_))


barrel((-52, 48), 0, CLEAR, ["head"], .003)
barrel((48, 232), .002, SHELL, ["head"], .008)
barrel((232, 308), .002, CLOTH_, ["head"], .008)
for a in (48, -52):                                  # visor frame
    barrel((a - 3, a + 3), .005, METAL, ["head"], .012)
barrel((112, 116), .004, GLOW, ["head"], .006)
for sx in (-1, 1):                                   # hubs, with a lamp ahead of each
    b.tube(HUB + X * sx * .138, X * sx, [(0, .060, .060), (.010, .062, .062), (.024, .052, .052), (.030, .034, .034)], METAL, ["head"], sides=20, per=1)
    b.tube(HUB + X * sx * .165, X * sx, [(0, .022, .022), (.006, .020, .020)], SHELL, ["head"], sides=12, per=1)
    c = HUB + Vector((sx * .160, -.060, .048))
    b.tube(c + Y * .030, -Y, [(0, .014, .014), (.010, .022, .022), (.050, .024, .024), (.054, .021, .021)], SHELL, ["head"], wide=X, sides=14, per=1)
    b.tube(c - Y * .024, -Y, [(0, .018, .018), (.003, .014, .014)], GLOW, ["head"], wide=X, sides=14, per=1)
barrel((52, 154), .013, SHADE_, ["sunshield"], .003)         # stowed over the crown
barrel((50, 53), .016, METAL, ["sunshield"], .008)
b.stack([(1.470, .128, .124, .010), (1.480, .136, .132, .010), (1.500, .136, .132, .010), (1.506, .128, .124, .009)], METAL, ["chest"], sides=36, per=1)     # neck seal
b.stack([(1.498, .120, .116, .008), (1.525, .116, .112, .006), (1.540, .100, .098, .004)], CLOTH_, ["chest", "head"], sides=24, per=2)

# ---------------------------------------------------------------- pressure garment
WIDE = [(z, rx + .026, ry + .030, y) for z, rx, ry, y in TORSO if .85 < z < 1.45]
WIDE[0] = (.850, .172, .150, .004)
FULL = [(.800, .110, .110, .004), (.825, .155, .142, .004)] + WIDE + [(1.468, .128, .112, .010), (1.480, .110, .100, .010)]
b.stack(FULL, CLOTH_, ["hips", "spine", "chest"], sides=36, per=2)
for z in (1.085, 1.105, 1.125, 1.145):               # waist joint
    b.stack([(z - .009, .160, .128, 0), (z - .004, .172, .140, 0), (z + .004, .172, .140, 0), (z + .009, .160, .128, 0)], CLOTH_, ["hips", "spine"], sides=36, per=1, cap=False)


def seam(z):
    return math.radians(lerp(306, 252, min(max((1.45 - z) / .28, 0), 1)))


zs = [lerp(1.175, 1.445, i / 14) for i in range(15)]         # hard chest shell, closed along the same slanted seam as the uniform
row = lambda z, a0, a1, g, n=28: [surf(FULL, z, a0, g - .012)] + [surf(FULL, z, lerp(a0, a1, k / n), g) for k in range(n + 1)] + [surf(FULL, z, a1, g - .012)]
b.loops([[surf(FULL, zs[0], lerp(seam(zs[0]), math.radians(400), min(max((k - 1) / 28, 0), 1)), -.002) for k in range(31)]]
        + [row(z, seam(z), math.radians(400), .014) for z in zs]
        + [[surf(FULL, zs[-1], lerp(seam(zs[-1]), math.radians(400), min(max((k - 1) / 28, 0), 1)), -.002) for k in range(31)]], SHELL, ["chest", "spine"], cap=False, closed=False)
b.loops([[surf(FULL, z, seam(z) - .075, -.002), surf(FULL, z, seam(z) - .075, .010), surf(FULL, z, seam(z) - .010, .012), surf(FULL, z, seam(z) - .010, -.002)] for z in zs], METAL, ["chest", "spine"])
b.loops([[surf(FULL, z, seam(z) - .055, .008), surf(FULL, z, seam(z) - .055, .0130), surf(FULL, z, seam(z) - .030, .0135), surf(FULL, z, seam(z) - .030, .008)] for z in zs], GLOW, ["chest", "spine"])
# chest controls on the right, where the left hand reaches them
p = surf(FULL, 1.300, math.radians(250), .010)
face = Matrix.Translation(p) @ Matrix.Rotation(math.radians(-20), 4, "Z")
b.block(face, (.088, .036, .070), SHELL, ["chest"])
for i, m in enumerate((GLOW, METAL, METAL)):
    b.block(face @ Matrix.Translation(((i - 1) * .025, -.020, .016)), (.017, .008, .014), m, ["chest"])
b.block(face @ Matrix.Translation((0, -.019, -.013)), (.066, .004, .020), EYE, ["chest"])
# belt, tether ring and tool loops
b.stack([(.985, .188, .152, .002), (.990, .196, .160, .002), (1.020, .194, .158, .002), (1.025, .186, .150, .002)], SHELL, ["hips"], sides=36, per=1, cap=False)
TETHER = Vector((.085, -.165, 1.005))
b.loops([[TETHER + Vector(((.022 + .0045 * math.cos(v)) * math.cos(u), .0045 * math.sin(v) - .008, (.022 + .0045 * math.cos(v)) * math.sin(u) - .014)) for v in (2 * math.pi * k / 8 for k in range(8))]
         for u in (2 * math.pi * i / 20 for i in range(21))], METAL, ["hips"], cap=False)
b.block(Matrix.Translation(TETHER + Vector((0, .004, .008))), (.030, .016, .022), METAL, ["hips"])
for a in (200, 218, 236):
    c = surf(FULL, 1.0, math.radians(a), .022)
    rz = Matrix.Translation(c) @ Matrix.Rotation(math.radians(a - 270), 4, "Z")
    b.block(rz @ Matrix.Translation((0, 0, -.045)), (.022, .008, .060), METAL, ["hips"])

# ---------------------------------------------------------------- limbs
ribs = lambda t0, n, step_, lo, hi: [r for i in range(n) for r in ((t0 + i * step_, lo, lo), (t0 + (i + .5) * step_, hi, hi))] + [(t0 + n * step_, lo, lo)]
for tag, sx in (("L", 1), ("R", -1)):
    d, o = side(ARM_DIR, sx), side(SHOULDER, sx)
    A = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
    b.tube(o, d, [(-.050, .030, .028), (-.030, .058, .052), (0, .070, .064), (.03, .069, .064)], CLOTH_, A[:2], per=2)
    b.tube(o, d, ribs(.02, 3, .020, .058, .067), CLOTH_, A[:2], per=1)
    b.tube(o, d, [(.075, .056, .055), (.080, .064, .062), (.150, .062, .060), (.215, .058, .056), (.220, .050, .048)], SHELL if sx > 0 else CLOTH_, A[1:2], per=1)
    b.tube(o, d, ribs(.212, 7, .021, .047, .056), CLOTH_, A[1:], per=1)
    b.tube(o, d, [(.352, .050, .048), (.357, .058, .056), (.430, .054, .052), (.500, .048, .046), (.505, .042, .040)], SHELL, A[2:], per=1)
    b.tube(o, d, [(.503, .046, .044), (.507, .053, .051), (.528, .053, .051), (.532, .046, .044)], METAL, A[2:], per=1)
    b.tube(o, d, [(.516, .0545, .0525), (.521, .0545, .0525)], GLOW, A[2:], per=1)
    b.tube(o, d, [(.530, .044, .042), (.550, .042, .036), (.575, .036, .026)], CLOTH_, [f"forearm_{tag}", f"hand_{tag}"], per=2)
    selvane_hand(b, tag, sx, CLOTH_, .0045)
    q = o + d * .605 + Vector((sx * .766, 0, .643)) * .021          # shell plate on the back of the glove
    b.block(Matrix.Translation(q) @ Matrix((Y, d, Y.cross(d))).transposed().to_4x4(), (.056, .070, .010), SHELL, [f"hand_{tag}"], .3)
    L, x = [f"thigh_{tag}", f"shin_{tag}"], sx * .092
    b.stack([(.56, .064, .070, -.002), (.65, .073, .080, 0), (.80, .082, .094, .002), (.90, .078, .096, .002), (.945, .056, .078, .002)], CLOTH_, L[:1] + ["hips"], x=x, sides=24, per=3)
    b.stack([(.660, .074, .080, -.002), (.665, .083, .090, -.002), (.780, .091, .103, .001), (.785, .082, .094, .001)], SHELL if sx > 0 else CLOTH_, L[:1], x=x, sides=24, per=1)
    b.stack([(z_, r_, r_ + .005, -.002) for z_, r_, _ in ribs(.425, 7, .022, .058, .069)], CLOTH_, L, x=x * 1.02, sides=24, per=1)
    b.block(Matrix.Translation((x * 1.02, -.070, .505)), (.080, .026, .090), SHELL, L, .3)       # knee plate
    b.stack([(.150, .050, .058, .012), (.27, .061, .067, .009), (.38, .068, .074, .003), (.432, .062, .068, 0)], CLOTH_, L[1:], x=sx * .098, sides=24, per=3)
    F = [f"shin_{tag}", f"foot_{tag}"]
    b.stack([(.255, .066, .072, .009), (.262, .074, .080, .009), (.350, .080, .086, .004), (.357, .070, .076, .004)], SHELL if sx < 0 else CLOTH_, L[1:], x=sx * .098, sides=24, per=1)
    b.stack([(.014, .054, .140, -.043), (.040, .057, .142, -.042), (.068, .056, .124, -.030), (.095, .054, .092, -.010), (.130, .056, .070, .008), (.200, .060, .066, .012), (.268, .064, .070, .010)],
            CLOTH_, F, x=sx * .098, sides=28, per=3)
    b.stack([(0, .054, .140, -.043), (.004, .060, .147, -.043), (.018, .060, .147, -.043), (.022, .056, .142, -.043)], METAL, F[1:], x=sx * .098, sides=28, per=1)       # magnetic sole
    b.stack([(.0225, .0585, .1445, -.043), (.027, .0585, .1445, -.043)], GLOW, F[1:], x=sx * .098, sides=28, per=1)
    b.block(Matrix.Translation((sx * .098, -.125, .062)) @ Matrix.Rotation(math.radians(24), 4, "X"), (.080, .080, .018), SHELL, F[1:], .3)

# ---------------------------------------------------------------- life support and thruster pack
C = ["chest"]
hex_x = lambda w0, w1, z, y0, y1, c: [Vector(p) for p in ((-w0, y0, z), (w0, y0, z), (w0, y1 - c, z), (w1, y1, z), (-w1, y1, z), (-w0, y1 - c, z))]
b.loops([hex_x(.110, .060, 1.060, .125, .215, .02), hex_x(.150, .090, 1.085, .115, .270, .04), hex_x(.165, .080, 1.400, .110, .285, .05), hex_x(.120, .060, 1.465, .115, .235, .04)], SHELL, C, smooth=False)
for z in (1.15, 1.34):                               # straps round to the shoulders and waist
    b.block(Matrix.Translation((0, .275, z)), (.110, .022, .020), METAL, C)
b.block(Matrix.Translation((.035, .282, 1.245)), (.020, .012, .120), GLOW, C)
b.block(Matrix.Translation((-.035, .280, 1.245)), (.070, .014, .120), CLOTH_, C)
for sx in (-1, 1):
    b.tube(Vector((sx * .062, .150, 1.455)), Vector((sx * .25, -.42, .22)), [(0, .013, .013), (.075, .013, .013)], CLOTH_, C, wide=X, sides=10, per=2)      # air hoses to the neck seal
JETS = []
for sx in (-1, 1):
    for pod, dirs in ((Vector((sx * .195, .225, 1.525)), ((sx, 0, .25), (0, 0, 1), (0, 1, 0), (0, -1, .12))),
                      (Vector((sx * .250, .205, .990)), ((sx, .3, 0), (0, .25, -1), (0, 1, 0), (sx * .75, -.66, 0)))):
        b.block(Matrix.Translation(pod), (.056, .056, .056), SHELL, C, .28)
        root_ = Vector((sx * .135, .215, 1.400 if pod.z > 1.2 else 1.110))       # a strut carries each pod off the pack
        reach_ = pod - root_
        b.tube(root_, reach_, [(0, .021, .017), (reach_.length * .5, .017, .014), (reach_.length - .015, .014, .012)], METAL, C, sides=10, per=1)
        for v in dirs:
            v = Vector(v).normalized()
            w = v.orthogonal().normalized()
            b.tube(pod + v * .024, v, [(0, .009, .009), (.010, .008, .008), (.026, .0155, .0155)], METAL, C, wide=w, sides=10, per=1)
            b.tube(pod + v * .0502, v, [(0, .0125, .0125), (.0006, .011, .011)], EYE, C, wide=w, sides=10, per=1)
            JETS.append((pod + v * .052, v))

rig = make_rig("SelvaneRig")
suit = b.skin("SelvaneSuit", rig)
face = selvane_face(rig, "violet")
base_ = np.array([v.co for v in face.data.vertices])
for key in face.data.shape_keys.key_blocks:          # the head must stay clear of the helmet in every face it can make
    co = np.empty(len(base_) * 3, np.float32)
    key.data.foreach_get("co", co)
    co = co.reshape(-1, 3)
    co = co[co[:, 2] > 1.545] - np.array(HUB)
    inner = np.interp(np.abs(co[:, 0]), [x for x, _ in PROFILE if x >= 0], [q for x, q in PROFILE if x >= 0]) - .007
    gap = inner - np.hypot(co[:, 1], co[:, 2])
    k = int(gap.argmin())
    if key.name in ("Basis", "viseme_aa", "smile", "brows_up"):
        print("HELMET GAP", key.name, "mm", round(float(gap.min()) * 1000, 1), "at", (co[k] + np.array(HUB)).round(3), "side", round((.138 - float(np.abs(co[:, 0]).max())) * 1000, 1))
parts = [rig, suit, face, *hand_empties(rig)]


def aimed(p, d):
    """Matrix whose -Y axis points along d."""
    y = -Vector(d).normalized()
    x = y.cross(Z if abs(y.z) < .9 else X).normalized()
    m = Matrix((x, y, x.cross(y))).transposed().to_4x4()
    m.translation = p
    return m


for i, (p, v) in enumerate(JETS):
    parts.append(bone_empty(rig, f"RCS_{i + 1:02d}", "chest", aimed(p, v), .04))
parts.append(bone_empty(rig, "Tether", "hips", aimed(TETHER + Vector((0, -.012, -.014)), -Y), .04))
for tag, sx in (("L", 1), ("R", -1)):
    parts.append(bone_empty(rig, f"Lamp_{tag}", "head", aimed(HUB + Vector((sx * .160, -.090, .048)), (0, -1, -.12)), .05))
collision("Suit", rig, [Vector((r * math.cos(a), .04 + r * math.sin(a), z)) for z, r in ((0, .16), (.09, .27), (.18, .31), (1.72, .31), (1.82, .25), (1.89, .12)) for a in (2 * math.pi * k / 12 for k in range(12))])
capsule = bpy.data.objects["Collision_Suit"]
unwrap([capsule])
parts.append(capsule)

# ---- the pack must be able to push and turn the wearer every way
com = Vector((0, .03, 1.02))
M = np.array([[*(-v), *((p - com).cross(-v) / .5)] for p, v in ((p, v.normalized()) for p, v in JETS)]).T


def shortfall(target):
    x, y, t = (np.zeros(M.shape[1]), np.zeros(M.shape[1]), 1.0)
    step = 1 / np.linalg.norm(M, 2) ** 2
    for _ in range(5000):
        nx = np.maximum(0, y - step * M.T @ (M @ y - target))
        nt = (1 + math.sqrt(1 + 4 * t * t)) / 2
        x, y, t = nx, nx + (t - 1) / nt * (nx - x), nt
    return float(np.linalg.norm(M @ x - target))


print("SUIT THRUST shortfall on 12 directions", round(max(shortfall(s * np.eye(6)[i]) for i in range(6) for s in (-1, 1)), 4))


# ---------------------------------------------------------------- clips
def drift(k):
    s, c = math.sin(k), math.cos(k)
    p = {"spine": [(X, 5 + 2 * s)], "chest": [(X, 4)], "head": [(X, -8 - 2 * s), (Z, 6 * c)]}
    for tag, sx in (("L", 1), ("R", -1)):
        p.update({f"upper_arm_{tag}": [(Y, sx * (6 + 4 * c * sx)), (X, -26 + 5 * s * sx)], f"forearm_{tag}": [(X, -34 + 5 * c)], f"hand_{tag}": [(X, -8)],
                  f"fingers_{tag}": [(Y, sx * 22)], f"fingertips_{tag}": [(Y, sx * 20)],
                  f"thigh_{tag}": [(X, -20 + 7 * s * sx), (Y, -sx * 5)], f"shin_{tag}": [(X, 38 + 5 * c * sx)], f"foot_{tag}": [(X, 16)]})
    return p


def stride(k):
    p = stand(1)
    for tag, sx in (("L", 1), ("R", -1)):
        ph = k + (0 if sx > 0 else math.pi)
        thigh = -6 - 21 * math.sin(ph)
        shin = 8 + 34 * max(0, math.cos(ph)) ** 1.5
        p.update({f"thigh_{tag}": [(X, thigh)], f"shin_{tag}": [(X, shin)], f"foot_{tag}": [(X, -(thigh + shin) + 10 * max(0, math.cos(ph)))],
                  f"upper_arm_{tag}": [(Y, sx * 20), (X, 15 * math.sin(ph))], f"forearm_{tag}": [(X, -26)]})
    p["chest"] = [(X, 5), (Z, 4 * math.sin(k))]
    p["head"] = [(X, -5)]
    return p


def grab(u, close):
    p = merged(drift(0))
    p["upper_arm_R"] = [(Y, lerp(-2, 10, u)), (X, lerp(-26, -112, u))]
    p["forearm_R"] = [(X, lerp(-29, -14, u))]
    p["head"] = [(X, lerp(-8, -20, u)), (Z, lerp(6, -8, u))]
    p["chest"] = [(X, 4), (Z, 9 * u)]
    p["fingers_R"], p["fingertips_R"] = [(Y, -lerp(4, 70, close))], [(Y, -lerp(4, 66, close))]
    return p


NOT_SHIELD = ("sunshield",)
floating = clip_track(rig, "EVA_Float", [(1 + i * 15, drift(2 * math.pi * i / 8), (0, 0, 0)) for i in range(9)], skip=NOT_SHIELD)
walking = clip_track(rig, "EVA_Walk", [(1 + i * 5, stride(2 * math.pi * i / 8), (0, 0, -.022)) for i in range(9)], skip=NOT_SHIELD)
reaching = clip_track(rig, "EVA_Reach", [(1, grab(0, 0), (0, 0, 0)), (20, grab(1, 0), (0, 0, 0)), (32, grab(1, 1), (0, 0, 0)), (45, grab(1, 1), (0, 0, 0))], skip=NOT_SHIELD)
shut = clip_track(rig, "Visor_Close", [(f, {"sunshield": [(X, a)]}, None) for f, a in ((1, 0), (24, 100))], only=("sunshield",))
scene.frame_start, scene.frame_end = 1, 121
export_character("selvane_eva.glb", parts, rig)
export_tones("selvane_eva.glb")
print("TRIANGLES", triangles([suit, face]), "influences", max(len(v.groups) for v in suit.data.vertices), "height", round(max(v.co.z for v in suit.data.vertices), 3), "materials", len(suit.data.materials))
capsule.hide_render = True

# ---------------------------------------------------------------- pictures
cam = studio()
pose(rig, stand())
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "selvane_eva.blend"))
picture(cam, "22_eva_front", (-1.1, -4.4, 1.30), (0, 0, .945), 71)
picture(cam, "23_eva_back", (1.5, 4.2, 1.45), (0, 0, .945), 71)
picture(cam, "test_eva_face", (-.5, -1.4, 1.75), (0, 0, 1.55), 75)
for n, c, f in (("test_eva_walk", walking, 11), ("test_eva_reach", reaching, 40)):
    play(rig, c, f)
    picture(cam, n, (-2.8, -3.4, 1.35), (0, 0, .98), 65)
rig.animation_data.action = None
pose(rig, {**stand(), "sunshield": [(X, 100)]})
picture(cam, "test_eva_shield", (-.6, -1.5, 1.75), (0, 0, 1.55), 75)
asked = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not asked or "24_eva_spacewalk" in asked:
    for o in [o for o in bpy.data.objects if o.type in ("LIGHT", "CAMERA") or o.name == "StudioFloor"]:
        bpy.data.objects.remove(o)
    known = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "unspoken_answer.glb"))
    ship = [o for o in bpy.data.objects if o not in known]
    for o in ship:
        o.hide_render = o.name.startswith(("Collision_", "Trigger_"))
        if o.animation_data:
            for t in o.animation_data.nla_tracks:
                t.mute = t.name not in ("Airlock_01_Open", "Weapons_Deploy")
                for st in t.strips:
                    st.extrapolation = "HOLD"
    LIGHTS, cam = space_scene()
    scene.frame_set(100)
    bpy.context.view_layer.update()
    lock_ = next(o for o in ship if o.name.startswith("Airlock_01") and o.type == "EMPTY" and "Door" not in o.name).matrix_world.normalized()
    out_ = -lock_.col[1].xyz
    away = Vector((out_.x, out_.y, 0)).normalized()
    for o in ship:
        o.hide_viewport = o.hide_render
    bpy.context.view_layer.update()
    hit, spot, up_, *_ = scene.ray_cast(bpy.context.evaluated_depsgraph_get(), lock_.translation + away * 2.0 - Y * 1.1 + Z * 1.5, -Z)
    print("SPACEWALK stands on the hull:", hit, tuple(round(c, 2) for c in spot), "slope", round(math.degrees(up_.angle(Z)), 1))
    ahead = (-Y * 1.0 + away * .55)
    ahead = (ahead - up_ * ahead.dot(up_)).normalized()
    pose(rig, merged(stride(1.2), upper_arm_R=[(Y, 4), (X, -62)], forearm_R=[(X, -30)], head=[(X, -6), (Z, 10)]))
    rig.matrix_world = basis((-ahead).cross(up_), up_, spot + up_ * .01)
    lamp("Airlock lamp", lock_.translation - out_ * .8, 60, (1, .72, .42))
    lamp("Suit fill", spot + away * 2.2 - Y * 2.6 + Z * 2.6, 420, (1, .88, .80), 1.2)
    lamp("Hull fill", spot + away * 5.0 - Y * 5.0 + Z * 5.0, 1500, (.92, .88, 1), 3)
    eye_ = spot + away * 3.4 - Y * 4.4 + Z * 1.75
    look_ = spot + Z * 1.15 - away * .5 + Y * .5
    picture(cam, "24_eva_spacewalk", eye_, look_, 30)
    for o, v in zip(LIGHTS, ((.75, -.62, -.55), (-.65, .35, .75), (-.5, .3, -.8))):
        o.rotation_euler = (cam.matrix_world.to_3x3() @ Vector(v)).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.render.render(write_still=True)
print("BUILD OK")
