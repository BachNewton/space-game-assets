"""Builds the Brannoc spacewalk suit: same body and bones as the crew member, sealed for vacuum.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_eva_suit.py
      optional, after `--`: --only 22_eva_front, --out DIR, --draft

Writes brannoc_eva.blend, brannoc_eva.glb and renders 22 to 24. Clips: EVA_Float (loop), EVA_Walk (loop), EVA_Reach, Visor_Close.
Extra bone: visor, which swings the sun shield. The spacewalk picture loads oathkeepers_anvil.glb, so build the ship first.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brannoc import *  # noqa: E402,F403
import build_character as people  # noqa: E402
from heads import person, put_head, save_tones  # noqa: E402

ONLY, OUT = options(sys.argv)
scene = people.scene
FABRIC, HARD, OXB, GLASS, DARK, METAL, LIGHT = range(7)
glass = material("Clear visor", (.05, .045, .04), 0, .06)
glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .14
glass.surface_render_method = "BLENDED"
SUIT = [material("Suit weave", (.105, .088, .078), 0, .82), material("Black iron shell", (.050, .048, .050), .35, .46), material("Oxblood shell", (.120, .012, .010), .25, .44),
        glass, material("Seals and soles", (.010, .008, .009), 0, .5), people.CREW[people.METAL], material("Suit light", (1.0, .42, .14), 0, .5, 3.0)]
HC, HR = Vector((0, .022, 1.440)), Vector((.205, .226, .208))                  # helmet centre and radii
VR = .247                                                                      # sun shield radius
BONES["visor"] = (HC, HC + Vector((0, 0, .10)), "chest")

fig = Figure(SUIT)
CH = ["chest"]


def dome(az, el, k=1.0, r=HR):
    """Point on the helmet; az from straight ahead, el up from level, in degrees."""
    a, e = math.radians(az), math.radians(el)
    return HC + Vector((math.sin(a) * math.cos(e) * r.x, -math.cos(a) * math.cos(e) * r.y, math.sin(e) * r.z)) * k


def patch(az, el, mat, bones, k0, k1, r=HR, part=None, turn=0.0):
    """Closed curved plate over a grid of azimuths and elevations."""
    q = Matrix.Rotation(math.radians(turn), 3, "X")
    at = lambda a, e, k: HC + q @ (dome(a, e, k, r) - HC)
    ring = lambda k: [at(a, el[0], k) for a in az] + [at(az[-1], e, k) for e in el[1:]] + [at(a, el[-1], k) for a in az[-2::-1]] + [at(az[0], e, k) for e in el[-2:0:-1]]
    bm, verts = fig.bm, []
    grids = []
    for k in (k0, k1):
        g = [[bm.verts.new(at(a, e, k)) for a in az] for e in el]
        verts += [v for row in g for v in row]
        for i in range(len(el) - 1):
            for j in range(len(az) - 1):
                f = bm.faces.new((g[i][j], g[i][j + 1], g[i + 1][j + 1], g[i + 1][j]))
                f.material_index, f.smooth = mat, True
        grids.append(g)
    a, b = grids
    edge = lambda g: g[0] + [r_[-1] for r_ in g[1:]] + g[-1][-2::-1] + [r_[0] for r_ in g[-2:0:-1]]
    ea, eb = edge(a), edge(b)
    for i in range(len(ea)):
        f = bm.faces.new((ea[i], ea[(i + 1) % len(ea)], eb[(i + 1) % len(ea)], eb[i]))
        f.material_index = mat
    fig.own(verts, bones, part)


span = lambda a, b, n: [a + (b - a) * i / n for i in range(n + 1)]
W, E0, E1 = 62, -34, 33                                                        # window half angle, bottom and top
patch(span(-W, W, 14), span(E0, E1, 8), GLASS, CH, .965, .980)
patch(span(W, 360 - W, 24), span(E0, E1, 7), HARD, CH, .95, 1.0)               # sides and back
patch(span(-180, 180, 36), span(E1, 88, 6), HARD, CH, .95, 1.0)                # crown
patch(span(-180, 180, 36), span(-60, E0, 3), HARD, CH, .95, 1.0)               # chin band
for lo, hi in ((E0 - 4, E0 + 2), (E1 - 2, E1 + 4)):                            # brass window frame
    patch(span(-W - 3, W + 3, 14), [lo, hi], METAL, CH, .97, 1.045)
for lo, hi in ((-W - 4, -W + 2), (W - 2, W + 4)):
    patch([lo, hi], span(E0, E1, 6), METAL, CH, .97, 1.045)
patch(span(-9, 9, 2), span(E1 + 4, 84, 6), OXB, CH, .99, 1.03)                 # crest stripe
patch(span(171, 189, 2), span(-30, 84, 8), OXB, CH, .99, 1.03)
SR = Vector((VR, VR, VR))
patch(span(-W - 5, W + 5, 14), span(E0 - 3, E1 + 5, 8), METAL, ["visor"], .975, 1.0, SR, turn=-79)     # sun shield, parked over the crown
for s in (-1, 1):
    fr = frame(HC + Vector((s * .196, 0, 0)), s * X, Z)
    fig.solid(lambda bm: turned(bm, fr, [(.048, -.02), (.048, .040), (.040, .050)], [HARD, METAL], 20), CH)      # shield pivots
    fr2 = frame(HC + Vector((s * .218, -.055, -.095)), -Y, Z)
    fig.solid(lambda bm: turned(bm, fr2, [(.024, -.05), (.032, -.02), (.032, .035), (.027, .040), (.025, .030)], [HARD, HARD, METAL, METAL], 16, caps=(HARD, LIGHT)), CH)   # lamps

# torso: soft layer with a bellows waist, hard chest shell, neck ring
rows = []
for i in range(46):
    z = .615 + (1.262 - .615) * i / 45
    _, rx, ry, yc = section(TORSO, z)
    g = .030 + (.013 * abs(math.sin(math.pi * (z - .80) / .030)) if .80 < z < .98 else 0)
    rows.append((z, rx + g, ry + g, yc))
fig.stack(rows, FABRIC, ["hips", "spine", "chest", "thigh_L", "thigh_R"], sides=32, per=0)


def chest_shell(z0, z1, grow, mat, n=9, lip=.012):
    rs = []
    for i in range(n + 1):
        z = z0 + (z1 - z0) * i / n
        _, rx, ry, yc = section(TORSO, z)
        g = grow - (lip if i in (0, n) else 0)
        rs.append((z, rx * .97 + g, ry + g, yc))
    fig.stack(rs, mat, CH, sides=40, per=0)


chest_shell(.985, 1.245, .058, HARD, 11)
chest_shell(1.150, 1.215, .068, OXB, 4)
fig.solid(lambda bm: turned(bm, frame((0, .012, 1.248), Z, Y), [(.158, 0), (.178, .006), (.178, .032), (.166, .040), (.160, .060)], [METAL, METAL, HARD, HARD], 36), CH)
fig.stack([(.752, .245, .200, .004), (.756, .253, .208, .004), (.792, .253, .208, .003), (.796, .245, .200, .003)], DARK, ["hips"], sides=36, per=0)       # belt


def chest_box(bm):
    f = frame((0, -.232, 1.075), -Y, Z)
    plate(bm, f, 0, 0, .180, .115, .040, HARD, .010, base=-.03)
    plate(bm, f, 0, .012, .110, .046, .046, DARK, .004, base=0)
    for i, m in enumerate((LIGHT, LIGHT, METAL)):
        plate(bm, f, -.034 + i * .034, .012, .022, .030, .049, m, .002, base=0)
    for u in (-.060, 0, .060):                                                 # gloved-finger dials
        turned(bm, f @ Matrix.Translation((u, -.036, .03)), [(.013, 0), (.013, .018), (.010, .022)], METAL, 10)
    for sx in (-1, 1):                                                         # air hoses round to the pack
        pts = [Vector((sx * .085, -.250, 1.095)), Vector((sx * .170, -.255, 1.130)), Vector((sx * .262, -.190, 1.115)), Vector((sx * .330, -.060, 1.050)), Vector((sx * .310, .110, 1.020)), Vector((sx * .220, .235, 1.040))]
        path = [Vector(p) for p in smooth([list(p) for p in pts], 4)]
        for a, b in zip(path, path[1:]):
            rod(bm, a, b + (b - a).normalized() * .004, .0155, DARK, 8)
    for w0, w1, z0, z1 in ((-.021, .021, -.020, -.014), (-.021, -.015, -.016, .016), (.015, .021, -.016, .016), (-.004, .004, -.006, .022)):
        lp = [[surf(TORSO, 1.183 + z, math.radians(-57) + w / .20, g) for w, g in ((w0, .060), (w0, .0725), (w1, .0725), (w1, .060))] for z in (z0, z1)]
        skin(bm, lp, METAL)


fig.solid(chest_box, CH)


def pack(bm):
    lp = lambda g, y: [Vector((x, y, z)) for x, z in ((-.20 + g, .80 + g), (.20 - g, .80 + g), (.235 - g, .88), (.235 - g, 1.20), (.17 - g, 1.285 - g), (-.17 + g, 1.285 - g), (-.235 + g, 1.20), (-.235 + g, .88))]
    skin(bm, [lp(0, .165), lp(0, .335), lp(.030, .372)], [HARD, HARD], (HARD, HARD))
    f = frame((0, .372, 1.04), Y, Z)
    plate(bm, f, 0, .075, .280, .170, .020, OXB, .010, base=-.01)
    for i in range(5):                                                         # ribbed cooler
        plate(bm, f, 0, -.055 - i * .030, .260, .015, .022, METAL, .004, base=-.01)
    plate(bm, f, 0, .075, .070, .018, .025, LIGHT, .003, base=0)
    for sx in (-1, 1):                                                         # gas bottles, one either side
        turned(bm, frame((sx * .215, .270, .855), Z, Y), [(.030, -.035), (.052, -.010), (.052, .215), (.034, .245), (.018, .250), (.018, .275)], [METAL, OXB, METAL, METAL, METAL], 16)


fig.solid(pack, CH)
jets = []


def booms(bm):
    for sx in (-1, 1):
        for x, z, zr in ((.430, 1.360, 1.225), (.345, .700, .865)):
            rod(bm, (sx * .20, .300, zr), (sx * (x - .030), .320, z), .016, ASH, 8)
            # upper clusters look outward, lower ones downward, so no jet crosses the arms or legs
            n_ = sx * X if z > 1 else -Z
            m = frame((sx * (x - .030), .320, z), n_, Z if z > 1 else Y) @ Matrix.Scale(.075, 4)
            small, marks = bmesh.new(), []
            rcs(small, Matrix(), 0, 0, 1.0, marks)
            tmp = bpy.data.meshes.new("cluster")
            bmesh.ops.transform(small, matrix=m, verts=small.verts)
            small.to_mesh(tmp)
            small.free()
            bm.from_mesh(tmp)
            jets.extend((m @ p, (m.to_3x3() @ d).normalized()) for p, d in marks)


before = len(fig.bm.faces)
fig.solid(booms, CH)
fig.bm.faces.ensure_lookup_table()
slot = {IRON: HARD, SCORCH: HARD, ASH: METAL, OX: OXB, BRASS: METAL, SOOT: DARK, WINDOW: LIGHT, EMBER: LIGHT, CORE: LIGHT}      # kit palette to suit palette
for f in fig.bm.faces[before:]:
    f.material_index = slot[f.material_index]

for tag, s in (("L", 1), ("R", -1)):
    d, o = Vector((s * ARM_DIR.x, 0, ARM_DIR.z)), Vector((s * SHOULDER.x, SHOULDER.y, SHOULDER.z))
    w0, arm = UPPER + FORE, [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
    rows = []
    for i in range(33):                                                        # sleeve with bellows at shoulder and elbow
        t = -.055 + (w0 + .02) * i / 32
        base = section([(-.055, .080, .074, 0), (0, .100, .092, 0), (.08, .096, .088, 0), (.17, .086, .080, 0), (UPPER, .080, .077, 0), (UPPER + .10, .084, .080, 0), (w0 - .03, .074, .070, 0)], t)
        g = .010 * abs(math.sin(math.pi * t / .026)) if UPPER - .055 < t < UPPER + .055 or t < .045 else 0
        rows.append((t, base[1] + g, base[2] + g))
    fig.tube(o, d, rows, FABRIC, arm, sides=18, per=0)
    fig.tube(o, d, [(.050, .097, .090), (.052, .111, .104), (.074, .110, .103), (.076, .097, .090)], METAL, [f"upper_arm_{tag}"], sides=24, per=0)
    fig.tube(o, d, [(.080, .100, .092), (.084, .107, .099), (.165, .099, .092), (.170, .090, .084)], OXB, [f"upper_arm_{tag}"], sides=24, per=0)
    fig.tube(o, d, [(UPPER + .062, .084, .080), (UPPER + .068, .096, .091), (w0 - .050, .090, .085), (w0 - .042, .078, .074)], HARD, [f"forearm_{tag}"], sides=24, per=0)       # gauntlet
    fig.tube(o, d, [(w0 - .036, .072, .066), (w0 - .034, .082, .075), (w0 - .010, .082, .075), (w0 - .008, .070, .062)], METAL, [f"forearm_{tag}"], sides=24, per=0)                   # wrist seal
    hand, fingers = [f"hand_{tag}"], [f"hand_{tag}", f"fingers_{tag}"]
    fig.tube(o, d, [(w0 - .020, .058, .050), (w0 + .015, .058, .044), (w0 + .050, .066, .041), (w0 + .088, .068, .037), (w0 + .112, .060, .026)], FABRIC, hand)
    for i, length in enumerate((.078, .088, .084, .068)):
        fan = (d + Vector((0, (i - 1.5) * .06, 0))).normalized()
        root = o + d * (w0 + .094) + Vector((0, -.049 + i * .0327, 0))
        fig.tube(root, fan, [(0, .0165, .0175), (length * .5, .0160, .0165), (length * .75, .0150, .0150)], FABRIC, fingers, sides=12, per=2)
        fig.tube(root, fan, [(length * .70, .0168, .0168), (length * .95, .0150, .0150), (length * 1.08, .0070, .0070)], DARK, fingers, sides=12, per=2)
    fig.tube(o + d * (w0 + .020) + Vector((0, -.040, 0)), (d + Vector((0, -.80, 0))).normalized(), [(0, .0230, .0230), (.036, .0210, .0205), (.070, .0175, .0170), (.084, .008, .008)],
             FABRIC, hand, wide=Vector((0, 1, 0)).cross(d).normalized(), sides=12)
    if s > 0:                                                                  # wrist controls on the left forearm
        up = Vector((s * .80, 0, .60))
        fr = frame(o + d * (UPPER + .125) + up * .090, up, Y)

        def panel(bm):
            plate(bm, fr, 0, 0, .066, .078, .014, HARD, .004, base=-.012)
            plate(bm, fr, 0, .010, .046, .040, .017, LIGHT, .003, base=0)
            for q in (-.016, 0, .016):
                turned(bm, fr @ Matrix.Translation((q, -.026, .01)), [(.006, 0), (.006, .010)], METAL, 8)
        fig.solid(panel, [f"forearm_{tag}"])
    leg, x = [f"thigh_{tag}", f"shin_{tag}"], s * .124
    rows = []
    for i in range(29):
        z = .22 + .56 * i / 28
        b = section([(.22, .092, .096, .010), (.32, .098, .102, .006), (.42, .100, .104, -.004), (.54, .110, .116, 0), (.68, .118, .128, .002), (.78, .100, .118, .002)], z)
        g = .010 * abs(math.sin(math.pi * z / .028)) if .36 < z < .49 else 0
        rows.append((z, b[1] + g, b[2] + g, b[3]))
    fig.stack(rows, FABRIC, leg, x=x, sides=22, per=0)
    fig.stack([(.585, .116, .122, 0), (.589, .126, .132, 0), (.612, .127, .133, 0), (.616, .116, .124, 0)], METAL, [f"thigh_{tag}"], x=x, sides=26, per=0)     # hip joint ring

    def knee(bm):
        f = frame((x, -.112, .425), -Y, Z)
        plate(bm, f, 0, 0, .130, .110, .022, HARD, .016, base=-.02)
        plate(bm, f, 0, 0, .080, .062, .029, OXB, .010, base=0)
    fig.solid(knee, [f"shin_{tag}"])
    bx = s * .132
    fig.stack([(.030, .076, .158, -.044), (.060, .078, .158, -.043), (.090, .076, .140, -.034), (.120, .074, .108, -.012), (.150, .076, .094, .008), (.205, .096, .104, .013), (.262, .114, .120, .011),
               (.270, .104, .110, .011)], HARD, [f"shin_{tag}", f"foot_{tag}"], x=bx, sides=28, per=2)

    def sole(bm):
        lp = lambda g, z: [Vector((bx + sx * (.080 - g), y, z)) for sx, y in ((-1, .105 - g), (-1, -.150), (-.62, -.205 + g), (.62, -.205 + g), (1, -.150), (1, .105 - g))]
        skin(bm, [lp(.006, 0), lp(0, .006), lp(0, .030), lp(.010, .040)], [DARK, DARK, DARK])
        for y in (-.140, -.060, .050):                                         # magnet shoes showing at the sides, with a live light
            for q in (-1, 1):
                plate(bm, frame((bx + q * .080, y, .018), q * X, Z), 0, 0, .040, .016, .004, METAL if y != -.060 else LIGHT, .001, base=-.004)
    fig.solid(sole, [f"foot_{tag}"])


def belt(bm):
    f = frame((-.150, -.176, .775), Vector((-.55, -.83, 0)), Z)
    for k in range(12):                                                        # tether ring
        a, b = 2 * math.pi * k / 12, 2 * math.pi * (k + 1) / 12
        c = f @ Vector((0, -.018, .030))
        u, v = f.to_3x3() @ X, f.to_3x3() @ Y
        rod(bm, c + (u * math.cos(a) + v * math.sin(a)) * .026, c + (u * math.cos(b) + v * math.sin(b)) * .026, .0055, METAL, 6)
    plate(bm, f, 0, .012, .030, .024, .036, METAL, .004, base=-.01)
    for ang in (20, 160):                                                      # tool loops at the hips
        a = math.radians(ang)
        g = frame((.250 * math.cos(a), .205 * math.sin(a) + .004, .742), Vector((math.cos(a), math.sin(a), 0)), Z)
        for q in (-1, 1):
            plate(bm, g, q * .024, 0, .009, .060, .024, OXB, .002, base=0)
        plate(bm, g, 0, -.026, .056, .010, .024, OXB, .002, base=.004)


fig.solid(belt, ["hips"])
rig, pieces = fig.build("BrannocEVA")
pieces.append(put_head(rig, person(people.TONE), "BrannocEVA_Head"))         # hair pinned flat under the helmet, no plait
people.grip_empties(rig)
for i, (p, d) in enumerate(jets):
    bone_empty(rig, f"RCS_{i + 1:02d}", "chest", p, d)
bone_empty(rig, "Tether", "hips", (-.170, -.205, .757), (-.55, -.83, 0))
for t, s in (("L", 1), ("R", -1)):
    bone_empty(rig, f"Lamp_{t}", "chest", HC + Vector((s * .218, -.095, -.095)), (0, -1, 0))
helper_hull("Collision_Suit", [[Vector((r * 1.12 * math.cos(a), .03 + r * math.sin(a), z)) for a in [2 * math.pi * k / 12 for k in range(12)]]
                               for z, r in ((0, .22), (.10, .36), (1.40, .40), (1.60, .30), (1.70, .14))], rig)
shifted_jets = [(p - Vector((0, .06, .95)), d) for p, d in jets]               # turn about the wearer's own balance point
control_check(shifted_jets, "Brannoc suit")
rest = trees([o for o in rig.children if o.type == "MESH" and not is_helper(o)])
print("EXHAUST CLASH CHECK", [(i + 1, n) for i, (p, d) in enumerate(jets) for n, t in rest if t.ray_cast(p + d * .02, d, 3)[0] is not None] or "none")

# ---------------------------------------------------------------- clips
FLOAT = both(upper_arm=(.62, -.30, -.72), forearm=(.34, -.72, -.60), hand=(.10, -.85, -.52), fingers=(-.06, -.70, -.72), thigh=(.16, -.36, -.92), shin=(.05, .46, -.88), foot=(.08, -.62, -.78))


def drift(a, b):
    """Slow counter-swing of arms and legs, so nothing travels but nothing is frozen."""
    p = dict(FLOAT)
    for t, s in (("L", 1), ("R", -1)):
        ux, uy, uz = p[f"upper_arm_{t}"]
        p[f"upper_arm_{t}"] = (ux + s * .05 * a, uy + .08 * a * s, uz)
        tx, ty, tz = p[f"thigh_{t}"]
        p[f"thigh_{t}"] = (tx, ty + .09 * b * s, tz)
        sx, sy, sz = p[f"shin_{t}"]
        p[f"shin_{t}"] = (sx, sy - .07 * b * s, sz)
    return p, {"chest": [(X, 2 + 1.5 * a), (Z, 2.5 * b)], "head": [(X, -6 - 2 * a), (Z, 6 * b)]}, (0, 0, .01 * a)


floating = clip(rig, "EVA_Float", [(1 + 15 * i, *drift(math.sin(2 * math.pi * i / 8), math.cos(2 * math.pi * i / 8))) for i in range(9)])
STEP, LIFT, CYCLE = .17, .055, 60                                              # half stride, boot lift, frames in a loop
AN = {t: BONES[f"foot_{t}"][0] for t in "LR"}
keys, HIP_Y = [], -.050
for i in range(21):                                                            # each boot is planted for 62% of the loop, so one always holds
    u, ankles = i / 20, {}
    for t, off in (("L", 0), ("R", .5)):
        q = (u + off) % 1
        if q < .62:
            y, z = -STEP + 2 * STEP * q / .62, 0
        else:
            k = (q - .62) / .38
            e = k * k * (3 - 2 * k)
            y, z = STEP - 2 * STEP * e, LIFT * math.sin(math.pi * k) ** .8
        ankles[t] = AN[t] + Vector((0, y, z))
    sway = math.sin(2 * math.pi * (u - .06))
    hips = (.022 * sway, 0, HIP_Y + .008 * math.cos(4 * math.pi * u))
    legs, full = leg_aims(ankles, hips)
    swing = math.cos(2 * math.pi * u)
    arms = both(upper_arm=(.52, 0, -.85), forearm=(.30, -.50, -.81), hand=(.14, -.50, -.85), fingers=(-.02, -.55, -.83))
    for t, s in (("L", 1), ("R", -1)):
        x_, y_, z_ = arms[f"upper_arm_{t}"]
        arms[f"upper_arm_{t}"] = (x_, y_ + .18 * swing * s, z_)
    keys.append((1 + i * 3, {**arms, **legs}, {"chest": [(X, 5), (Z, 4 * swing)], "head": [(X, 2), (Z, -3 * swing)]}, hips, full))
walking = clip(rig, "EVA_Walk", keys)
print("BUILD WALK ground speed", round(2 * STEP / (.62 * CYCLE / FPS), 3), "m/s")
relaxed = drift(0, 1)
grab = {**FLOAT, **{"upper_arm_R": (-.34, -.80, .50), "forearm_R": (-.05, -.86, .50), "hand_R": (0, -.92, .38), "fingers_R": (0, -.45, -.90), "upper_arm_L": (.62, -.10, -.78), "thigh_R": (-.14, -.20, -.97)}}
far = {**grab, "fingers_R": (0, -.95, .30)}
reach = clip(rig, "EVA_Reach", [(1, *relaxed), (16, far, {"chest": [(Z, 8), (X, 1)], "head": [(X, -14), (Z, -4)]}, (0, 0, 0)), (24, grab, {"chest": [(Z, 14), (X, 0)], "head": [(X, -14), (Z, -8)]}, (0, -.02, .02)),
                               (46, grab, {"chest": [(Z, 11), (X, 0)], "head": [(X, -12), (Z, -6)]}, (0, -.03, .03))])
hold_still = {**STAND, **both(upper_arm=(.52, .02, -.85), forearm=(.34, -.22, -.90))}
visor = clip(rig, "Visor_Close", [(1, hold_still, {}, (0, 0, 0)), (4, hold_still, {"visor": [(X, -3)]}, (0, 0, 0)), (19, hold_still, {"visor": [(X, 80)]}, (0, 0, 0)), (24, hold_still, {"visor": [(X, 79)]}, (0, 0, 0))])
scene.frame_start, scene.frame_end = 1, 121
export_rig(rig, "brannoc_eva.glb")
save_tones("brannoc_eva.glb")
keep_channels("brannoc_eva.glb", lambda clip_, bone: clip_ in ("Mouth_Talk", "Blink") or (bone == "visor") == (clip_ == "Visor_Close"))     # the visor layers over any other clip

# feet: planted boots must stay level and move at one speed
play(rig, walking, 1)
drops = []
for f in range(1, 61, 3):
    play(rig, walking, f)
    drops.append(min(rig.pose.bones[f"foot_{t}"].head.z for t in "LR") - .09)
print("WALK CHECK planted ankle height error", round(max(abs(q) for q in drops) * 1000, 1), "mm")
n = 0
for ob in pieces:
    ob.data.calc_loop_triangles()
    n += len(ob.data.loop_triangles)
print("BUILD OK triangles", n, "materials", len(pieces[0].data.materials), "height", round(max(v.co.z for v in pieces[0].data.vertices), 2))

studio()
cam = camera_and_look()
cam.data.lens = 62
play(rig, visor, 1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "brannoc_eva.blend"), compress=True)
for name, loc, c, f in (("22_eva_front", (.95, -3.5, 1.15), visor, 1), ("23_eva_back", (-1.30, 3.35, 1.35), visor, 1), ("x_visor", (.95, -3.5, 1.15), visor, 24), ("x_walk", (3.4, -1.0, 1.0), walking, 10),
                        ("x_float", (2.0, -3.0, 1.0), floating, 31), ("x_reach", (2.0, -3.0, 1.0), reach, 46)):
    if name not in ONLY if ONLY else name.startswith("x_"):
        continue
    play(rig, c, f)
    aim(cam, loc, (0, 0, .84))
    shoot(OUT, name, (900, 1200))
if not ONLY or "24_eva_spacewalk" in ONLY:
    for ob in list(scene.objects):
        if ob.type == "LIGHT" or ob.name == "Floor":
            bpy.data.objects.remove(ob)
    had = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "oathkeepers_anvil.glb"))
    ship = [o for o in scene.objects if o not in had]
    for o in ship:
        if is_helper(o):
            o.hide_render = True
        if o.animation_data:
            o.animation_data.action = None
            for t in o.animation_data.nla_tracks:
                t.mute = not (t.name.startswith("Airlock_01_Open"))
    starfield()
    point_along(suns(), (-.62, .60, -.50))
    lamp("SoftFront", "SUN", 2.6, (1, .90, .80), toward=(-.55, .80, -.05), angle=math.radians(50))
    lock = next(o for o in ship if o.name == "Airlock_01")
    lamp("LockLamp", "POINT", 110, (1, .72, .45), lock.matrix_world.translation + Vector((-1.6, 0, 2.0)), shadow_soft_size=.6)
    rig.rotation_euler = (math.radians(4), math.radians(6), math.radians(-70))
    play(rig, reach, 46)
    bpy.context.view_layer.update()
    palm = next(o for o in rig.children if o.name.startswith("Hand_R")).matrix_world.translation
    rig.location = Vector((14.47, -9.80, 14.75)) - palm                        # hand on the rail beside the airlock door
    bpy.context.view_layer.update()
    for t, s in (("L", 1), ("R", -1)):
        m = rig.matrix_world
        lamp("Head" + t, "SPOT", 9, (1, .75, .5), m @ (HC + Vector((s * .218, -.11, -.095))), m.to_3x3() @ Vector((0, -1, -.15)), spot_size=1.5, spot_blend=1, shadow_soft_size=.08)
    cam.data.lens = 33
    aim(cam, (19.4, -13.6, 14.7), (14.9, -7.9, 14.45))
    shoot(OUT, "24_eva_spacewalk")
