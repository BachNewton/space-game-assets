"""Oshene spacewalk suit, built on the crew member's own body and skeleton.

A tall helmet and a long bellows collar leave the neck free to bow. Hard plates cover the chest, hips, shins and
forearms; bearing rings and pleated joints sit between them. The pack holds air, power and a small thruster set.

Run: python ../tools/run_blender.py build_eva_suit.py [draft] [check] [none | render names]
Writes oshene_eva.glb and renders/22_* to 24_*. Meters, feet on the origin, facing -Y.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_character as crew
import build_ship as kit
from build_character import ARM_DIR, BONES, FORE, PALM, SHOULDER, TAU, UPPER, X, Y, Z, Figure, catmull, mirrored

scene = kit.scene
SKIN, FABRIC, SHELL, GOLD, SEAL, CLEAR, LIGHT, EYE, SHADE = range(9)
HELMET = [(1.700, .098, .102, .008), (1.735, .118, .128, .006), (1.790, .134, .150, .002), (1.860, .143, .164, 0), (1.930, .145, .168, .002), (2.000, .136, .158, .006),
          (2.055, .112, .130, .010), (2.090, .072, .084, .012), (2.105, .020, .024, .012)]
TORSO = [(1.030, .150, .116, .004), (1.10, .166, .128, .004), (1.17, .160, .122, .002), (1.24, .152, .114, 0), (1.31, .156, .116, 0), (1.40, .170, .128, -.002), (1.50, .184, .134, -.002),
         (1.575, .186, .124, .002), (1.630, .160, .110, .006), (1.665, .118, .104, .008)]


def materials():
    m = [kit.material("Oshene skin", (.50, .44, .68), 0, .6), kit.material("Suit fabric", (.40, .375, .34), 0, .8), kit.material("Suit shell", (.075, .073, .078), .25, .42),
         kit.material("Pale gold", (.86, .68, .40), 1.0, .28), kit.material("Seals", (.022, .021, .023), 0, .7), kit.material("Clear visor", (.03, .035, .04), 0, .04, 0, .12),
         kit.material("Ivory light", kit.IVORY_LIGHT, 0, .5, 2.4), kit.material("Eyes", (.010, .009, .013), 0, .30), kit.material("Sun shield", (.50, .36, .17), 1.0, .16)]
    m[CLEAR].surface_render_method = "BLENDED"
    return m


def ring(fig, center, axis, r, w, mat, bones, wide=Y, flat=1.0, sides=22):
    """Bearing or seal: a plain band round a limb."""
    a = Vector(axis).normalized()
    c = Vector(center) - a * w / 2
    fig.tube(c, a, [(0, r * .93, r * .93 * flat), (w * .12, r, r * flat), (w * .88, r, r * flat), (w, r * .93, r * .93 * flat)], mat, bones, wide=wide, sides=sides, per=1)


def band(fig, rows, z0, z1, grow, mat, bones, x=0.0, sides=44):
    """Ring that keeps to the shape of the part it sits on."""
    c = (z1 - z0) * .22
    loops = [[crew.surf(rows, zz, TAU * k / sides, g) + Vector((x, 0, 0)) for k in range(sides)]
             for zz, g in ((z0, -.006), (z0, grow - .002), (z0 + c, grow), (z1 - c, grow), (z1, grow - .002), (z1, -.006))]
    fig.loops(loops, mat, bones, cap=False)


def pleats(a, b, r0, r1, n, depth):
    """Rows for a pleated joint between two distances."""
    rows = []
    for i in range(2 * n + 1):
        t = i / (2 * n)
        r = r0 + (r1 - r0) * t + (depth if i % 2 else 0)
        rows.append((a + (b - a) * t, r, r))
    return rows


def window(t, k=1.0):
    """Point on the outline of the window as (angle from the front, height): a wide round-cornered shape, scaled by k."""
    c, s = math.cos(t), math.sin(t)
    return math.radians(84) * math.copysign(abs(c) ** .5, c) * k, .121 * math.copysign(abs(s) ** .5, s) * k


def on_helmet(ang, dz, grow=0.0):
    return crew.surf(HELMET, 1.905 + dz, -math.pi / 2 + ang, grow)


def helmet(fig):
    """Shell and glass are both laid out from the outline of the window, so the edge between them is one clean curve."""
    H, n = ["head"], 72
    ts = [TAU * (i + .5) / n for i in range(n)]
    outline = [window(t) for t in ts]
    glass = [[on_helmet(a * k, z * k) for a, z in outline] for k in (.02, .3, .55, .78, .92, 1)]
    fig.loops(glass, CLEAR, H, cap=False)      # open at the back: a cap there would cut through the face
    f = fig.bm.faces.new(fig.owners[-1][0][:n])
    f.material_index, f.smooth = CLEAR, True
    grid = []
    for q in kit.span(0, 1, 13):
        row = []
        for a, z in outline:               # from the outline out to the crown, the neck, or the line down the back
            k = 1 + (min(math.pi / max(abs(a), 1e-6), ((HELMET[-1][0] if z > 0 else HELMET[0][0]) - 1.905) / z if abs(z) > 1e-6 else 99) - 1) * q
            row.append(on_helmet(a * k, z * k))
        grid.append(row)
    fig.loops(grid, SHELL, H, cap=False)
    shell = fig.owners.pop()[0]
    bmesh.ops.remove_doubles(fig.bm, verts=shell, dist=.0008)
    shell = [v for v in shell if v.is_valid]
    crown = [e for e in {e for v in shell for e in v.link_edges} if e.is_boundary and min(v.co.z for v in e.verts) > 2.09]
    for f in bmesh.ops.holes_fill(fig.bm, edges=crown, sides=0)["faces"]:
        f.material_index, f.smooth = SHELL, True
    fig.owners.append((shell, H))
    rim = [[on_helmet(*window(t, k), g) for k, g in ((.965, -.004), (.970, .005), (.990, .0095), (1.035, .0095), (1.055, .005), (1.060, -.004))] for t in ts]
    fig.loops(rim + [rim[0]], GOLD, H, cap=False)

    def hard(bm):
        for s in (-1, 1):                  # lamps either side, and the pivots of the sun shield
            kit.lathe(bm, (s * .128, -.055, 2.055), (s * .128, -.12, 2.050), [(0, .012, SHELL), (.02, .020, SHELL), (.058, .020, GOLD), (.062, .016, LIGHT), (.066, .004, LIGHT)], None, 16)
            kit.lathe(bm, (s * .138, .010, 1.915), (s * .172, .010, 1.915), [(0, .030, SHELL), (.012, .028, SHELL), (.016, .018, GOLD), (.030, .016, GOLD)], None, 20)
    fig.hard(hard, H)


def suit(fig):
    trunk = ["hips", "spine", "chest"]
    fig.stack(TORSO, FABRIC, trunk, sides=36, per=2)
    # neck: long pleated collar from the chest ring to the helmet ring, so the head can still bow
    fig.stack([(z, r, r, .008) for z, r, _ in [(q[0], q[1], 0) for q in pleats(1.655, 1.725, .092, .092, 4, .007)]], SEAL, ["chest", "neck", "head"], sides=36, per=1, cap=False)
    collar = [(1.63, .122, .113, .008), (1.69, .112, .104, .008)]
    band(fig, collar, 1.632, 1.668, .013, GOLD, ["chest"])
    band(fig, HELMET, 1.701, 1.727, .007, GOLD, ["head"])

    def plate(rows, a0, a1, z0, z1, mat, bones, g=.012, nz=8, na=12):
        """Hard plate that follows a stack of sections."""
        for off in (0,):
            grid = []
            for i in range(nz + 1):
                z = z0 + (z1 - z0) * i / nz
                pull = 1 - .10 * abs(2 * i / nz - 1) ** 6
                loop = []
                for j in range(na + 1):
                    a = math.radians((a0 + a1) / 2 + (a1 - a0) / 2 * (2 * j / na - 1) * pull)
                    loop.append(crew.surf(rows, z, a, g))
                for j in range(na, -1, -1):
                    a = math.radians((a0 + a1) / 2 + (a1 - a0) / 2 * (2 * j / na - 1) * pull)
                    loop.append(crew.surf(rows, z, a, -.004))
                grid.append(loop)
            fig.loops(grid, mat, bones)

    plate(TORSO, -160, -20, 1.36, 1.615, SHELL, ["chest"], .014)
    plate(TORSO, -128, -52, 1.075, 1.165, SHELL, ["hips"], .013, 5)
    for k in range(4):                     # pleats at the waist
        fig.loops([[crew.surf(TORSO, 1.205 + k * .030 + dz, TAU * i / 48, g) for i in range(48)] for dz, g in ((-.012, -.003), (0, .006), (.012, -.003))], SEAL, ["hips", "spine", "chest"], cap=False)

    def chest_controls(bm):
        p = crew.surf(TORSO, 1.475, math.radians(-90), .012)
        kit.box(bm, (-.062, p.y - .022, 1.435), (.062, p.y + .01, 1.505), SHELL)
        kit.box(bm, (-.050, p.y - .025, 1.472), (.050, p.y - .02, 1.496), SEAL)
        for i in range(5):
            kit.box(bm, (-.044 + i * .018, p.y - .0265, 1.478), (-.032 + i * .018, p.y - .024, 1.490), LIGHT)
        for i in range(3):
            kit.tube(bm, (-.034 + i * .034, p.y - .020, 1.452), (-.034 + i * .034, p.y - .032, 1.452), .0105, .009, GOLD, None, 14)
        for s in (-1, 1):                  # hose fittings from the pack
            kit.lathe(bm, (s * .105, p.y + .012, 1.44), (s * .105, p.y - .02, 1.44), [(0, .020, GOLD), (.022, .018, GOLD), (.03, .010, SHELL)], None, 16)
    fig.hard(chest_controls, ["chest"])

    def belt(bm):
        for a in (-146, -120, -60, -34, 34, 146):              # tool loops: each hangs from two lugs on the belt
            p = crew.surf(TORSO, 1.112, math.radians(a), .018)
            n = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
            t = Z.cross(n)
            for q in (-.019, .019):
                kit.beam(bm, p + t * q - n * .010, p + t * q + n * .008, .013, GOLD)
            arc = [p + n * .004 + t * (.019 * math.cos(u)) + Z * (-.022 * (abs(math.sin(u)) ** .6)) for u in kit.span(0, math.pi, 8)]
            for u, v in zip(arc, arc[1:]):
                kit.beam(bm, u, v, .0075, GOLD)
        p = crew.surf(TORSO, 1.115, math.radians(-90), .022)   # tether ring
        kit.box(bm, (-.016, p.y - .008, 1.10), (.016, p.y + .02, 1.13), GOLD)
        pts = [Vector((.024 * math.cos(TAU * k / 16), p.y - .012, 1.095 + .024 * math.sin(TAU * k / 16))) for k in range(17)]
        for a, b in zip(pts, pts[1:]):
            kit.beam(bm, a, b, .007, GOLD)
    band(fig, TORSO, 1.100, 1.124, .018, SHELL, ["hips"])
    fig.hard(belt, ["hips"])

    for tag, sx in (("L", 1), ("R", -1)):
        d, o = mirrored(ARM_DIR, sx), mirrored(SHOULDER, sx)
        arm = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
        fig.tube(o, d, [(-.060, .030, .028), (-.036, .052, .048), (0, .068, .062), *pleats(.03, .11, .062, .058, 3, .006), (.13, .058, .056), (.24, .054, .053),
                        *pleats(.275, .395, .052, .050, 5, .006), (.42, .052, .050), (.55, .048, .046), (.635, .044, .042)], FABRIC, arm, per=1, sides=20)
        ring(fig, o + d * .022, d, .072, .022, GOLD, [f"upper_arm_{tag}"])
        ring(fig, o + d * .205, d, .059, .016, SHELL, [f"upper_arm_{tag}"])
        fig.tube(o + d * .435, d, [(0, .050, .048), (.012, .057, .055), (.15, .053, .051), (.165, .046, .044)], SHELL, [f"forearm_{tag}"], per=2, sides=24)
        ring(fig, o + d * .640, d, .050, .026, GOLD, [f"forearm_{tag}"])

        def wrist(bm, o=o, d=d, sx=sx):    # small display on the outside of the forearm
            n = -crew.palm_normal(sx)
            m = Matrix((Y, d, n)).transposed().to_4x4()
            m.translation = o + d * .515 + n * .053
            kit.box(bm, (-.024, -.038, -.008), (.024, .038, .008), SHELL, m)
            kit.box(bm, (-.019, -.030, .006), (.019, .030, .0095), SEAL, m)
            for i in range(3):
                kit.box(bm, (-.013, -.022 + i * .017, .009), (-.013 + .024 * (1 - .25 * i), -.016 + i * .017, .0105), LIGHT, m)
        fig.hard(wrist, [f"forearm_{tag}"])

        # legs
        leg = [f"thigh_{tag}", f"shin_{tag}"]
        x = sx * .098
        fig.stack([(.20, .056, .060, .010), (.30, .062, .067, .008), (.44, .066, .071, .003), *[(z, r, r + .004, 0) for z, r, _ in pleats(.505, .655, .064, .068, 5, .006)], (.70, .074, .080, 0),
                   (.86, .082, .092, .002), (.98, .082, .098, .003), (1.05, .070, .090, .004)], FABRIC, leg, x=x, sides=22, per=1)
        band(fig, [(.86, .082, .092, .002), (.98, .082, .098, .003), (1.05, .070, .090, .004)], .950, .970, .006, GOLD, [f"thigh_{tag}"], x)
        shin = [(.215, .064, .068, .010), (.225, .071, .076, .010), (.33, .073, .079, .007), (.450, .071, .077, .003), (.462, .064, .069, .003)]
        fig.stack(shin, SHELL, [f"shin_{tag}"], x=x, sides=28, per=2)
        fig.stack([(.745, .080, .086, .001), (.752, .084, .091, .001), (.88, .090, .100, .002), (.888, .084, .093, .002)], SHELL, [f"thigh_{tag}"], x=x, sides=28, per=2)
        fx = sx * .102                     # boots: rigid magnetic sole, softer upper
        foot = [f"shin_{tag}", f"foot_{tag}"]
        fig.stack([(0, .058, .150, -.048), (.004, .062, .155, -.048), (.030, .062, .155, -.048), (.034, .058, .150, -.048)], SHELL, [f"foot_{tag}"], x=fx, sides=32, per=1)
        fig.stack([(.030, .054, .143, -.046), (.060, .054, .134, -.040), (.090, .054, .104, -.018), (.120, .056, .074, .006), (.16, .058, .063, .012), (.215, .059, .063, .011)], FABRIC, foot, x=fx, sides=28)
        ring(fig, (fx, .012, .168), Z, .066, .020, GOLD, [f"shin_{tag}"], flat=1.06)

        def sole(bm, fx=fx):
            for y in (-.150, .055):        # magnet pads and their live marks
                kit.box(bm, (fx - .036, y - .030, -.001), (fx + .036, y + .030, .006), SEAL)
            for s in (-1, 1):
                kit.box(bm, (fx + s * .0605, -.10, .012), (fx + s * .0635, .02, .020), LIGHT)
        fig.hard(sole, [f"foot_{tag}"])
    crew.hands(fig, FABRIC, .0045)


PODS = [((sx * .335, .205, z), fz) for z, fz in ((1.600, 1), (.985, -1)) for sx in (1, -1)]


def pack(fig):
    def hard(bm):
        for y0, y1, w, z0, z1, mat in ((.120, .165, .150, 1.08, 1.60, SEAL), (.150, .285, .165, 1.05, 1.63, SHELL)):
            c = .035
            out = [(-w, z0 + c), (-w, z1 - c), (-w + c, z1), (w - c, z1), (w, z1 - c), (w, z0 + c), (w - c, z0), (-w + c, z0)]
            kit.ring_loft(bm, [[Vector((x * k, y, (z0 + z1) / 2 + (z - (z0 + z1) / 2) * k)) for x, z in out] for y, k in ((y0, 1), (y1 - .02, 1), (y1, .93))], [mat, mat])
        for s in (-1, 1):                  # two tall air bottles in recesses, and the thruster frame
            kit.lathe(bm, (s * .074, .285, 1.12), (s * .074, .285, 1.56), [(0, .018, GOLD), (.02, .044, FABRIC), (.05, .050, FABRIC), (.38, .050, FABRIC), (.42, .044, FABRIC), (.44, .016, GOLD)], None, 20)
            for z in (1.22, 1.46):
                kit.lathe(bm, (s * .074, .285, z), (s * .074, .285, z + .014), [(0, .053, GOLD), (.014, .053, GOLD)], None, 20)
            kit.beam(bm, (s * .335, .205, .985), (s * .335, .205, 1.600), .020, GOLD)
            for z in (1.12, 1.52):
                kit.beam(bm, (s * .15, .205, z), (s * .335, .205, z), .018, GOLD)
        kit.box(bm, (-.005, .284, 1.10), (.005, .292, 1.585), LIGHT)                         # the Order's single line of light
        for p, fz in PODS:
            p = Vector(p)
            sx = 1 if p.x > 0 else -1
            kit.box(bm, p - Vector((.022, .026, .026)), p + Vector((.022, .026, .026)), SHELL)
            for d in ((sx, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, fz)):
                d = Vector(d)
                kit.tube(bm, p + d * .020, p + d * .050, .007, .015, GOLD, None, 12, SEAL)
    fig.hard(hard, ["chest"])


def leg_to(sx, ankle, pitch=0.0, drop=0.0):
    """Aims for one leg that put the ankle at a point; pitch lifts the heel. drop is how far the hips are lowered."""
    tag = "L" if sx > 0 else "R"
    h, k, _ = BONES[f"thigh_{tag}"]
    a = BONES[f"shin_{tag}"][1]
    l1, l2 = (k - h).length, (a - k).length
    hip = h - Vector((0, 0, drop))
    d = Vector(ankle) - hip
    n = min(d.length, l1 + l2 - .002)
    u = d.normalized()
    e = (l1 * l1 - l2 * l2 + n * n) / (2 * n)
    pole = Vector((0, -1, 0))
    pole = (pole - u * pole.dot(u)).normalized()
    knee = hip + u * e + pole * math.sqrt(max(0, l1 * l1 - e * e))
    f = (BONES[f"foot_{tag}"][1] - BONES[f"foot_{tag}"][0]).normalized()
    f = Matrix.Rotation(math.radians(pitch), 3, "X") @ f
    return {f"thigh_{tag}": knee - hip, f"shin_{tag}": hip + u * n - knee, f"foot_{tag}": f}


STEP, DUTY, WALK = .23, .64, 72             # half stride in meters, share of the cycle a boot is held down, frames


def walk(t):
    """Magnetic boots: one is always locked to the hull. A boot rolls free, floats low, and is set down flat."""
    drop = .050
    p = {"turns": {}, "aims": {}, "hips": (0, 0, -drop)}
    for tag, sx, phase in (("L", 1, 0.0), ("R", -1, .5)):
        u = (t + phase) % 1.0
        a = BONES[f"shin_{tag}"][1]
        if u < DUTY:                       # held: moves back at a constant speed, exactly as fast as the suit advances
            y, z, pitch = -STEP + 2 * STEP * u / DUTY, 0, 0
        else:
            w = (u - DUTY) / (1 - DUTY)
            y = STEP - 2 * STEP * kit.smooth(.08, .92, w)
            z = .085 * math.sin(math.pi * min(1, w * 1.02)) ** 2 if w < .98 else 0
            pitch = 20 * math.sin(math.pi * min(1, w / .62)) if w < .62 else -8 * math.sin(math.pi * (w - .62) / .38)
        p["aims"].update(leg_to(sx, (a.x, a.y + y, a.z + z), pitch, drop))
        s = math.sin(TAU * (t + phase))
        p["turns"][f"upper_arm_{tag}"] = [(Y, sx * 20), (X, -14 + 9 * s)]
        p["turns"][f"forearm_{tag}"] = [(X, -34)]
        p["turns"][f"fingers_{tag}"] = [(Y, sx * 13)]
    p["turns"]["chest"] = [(X, 4), (Z, 2.5 * math.sin(TAU * t))]
    p["turns"]["head"] = [(X, 3)]
    return p


def drift(t):
    s, c = math.sin(TAU * t), math.cos(TAU * t)
    p = {"turns": {"chest": [(X, 4 + 1.5 * s)], "neck": [(X, 2)], "head": [(X, -4 - 2 * s), (Z, 5 * c)], "spine": [(X, 3)]}, "hips": (0, 0, 0)}
    for tag, sx, k in (("L", 1, 0), ("R", -1, .9)):
        q = math.sin(TAU * t + k)
        p["turns"].update({f"upper_arm_{tag}": [(Y, -sx * (2 + 2 * q)), (X, -30 - 4 * q)], f"forearm_{tag}": [(X, -42 - 4 * q)], f"fingers_{tag}": [(Y, sx * 15)],
                           f"thigh_{tag}": [(X, -20 - 3 * q), (Y, -sx * 4)], f"shin_{tag}": [(X, 40 + 4 * q)], f"foot_{tag}": [(X, 22)]})
    return p


def grab(k, grip):
    """Right hand goes out to a handhold ahead and above; the left arm trails for balance."""
    p = drift(0)
    up, fore = crew.reach(-1, (-.14, -.46, 1.70), (-.8, .2, -.7))
    p["aims"] = {"upper_arm_R": up, "forearm_R": fore, "hand_R": (Vector((.05, -.95, .30)), Vector((.05, -.30, -.95)))} if k else {}
    p["turns"].update(crew.grip("R", .25 + .75 * grip, (92, 74, 42)))
    p["turns"]["head"] = [(X, -9 * k), (Z, 6 * k)]
    return p


def sun_shield(rig):
    """Curved shield on the helmet's two pivots: parked over the crown, slides down over the window."""
    pivot = Vector((0, .010, 1.915))
    bm = bmesh.new()
    grid = []
    for i in range(15):
        a = math.radians(-62 + 124 * i / 14)
        loop = []
        for r in (1.075, 1.045):
            row = []
            for j in range(25):
                b = math.radians(-80 + 160 * j / 24)
                row.append(pivot + Vector((.152 * r * math.sin(b), -.182 * r * math.cos(b) * math.cos(a), .186 * r * math.cos(b) ** .6 * math.sin(a))))
            loop += row if r > 1.05 else row[::-1]
        grid.append(loop)
    kit.ring_loft(bm, grid, [0] * 14)
    keep = kit.MATS[0]
    kit.MATS[0] = rig.mats[SHADE]
    ob = kit.finish(bm, "SunShield", None, pivot, smooth_shade=True)
    kit.MATS[0] = keep
    kit.unwrap(ob)
    holder = rig.mark("ShieldPivot", "head", Matrix.Translation(pivot))
    ob.parent = holder
    ob.location = (0, 0, 0)
    up = math.radians(-112)
    ob.rotation_euler = (up, 0, 0)
    bpy.context.view_layer.update()
    kit.clip(ob, "Visor_Close", 31, lambda f: {"rotation_euler": (up * (1 - kit.smooth(1, 31, f)), 0, 0)}, 2)
    return ob


def make_suit():
    mats = materials()
    fig = Figure(mats)
    suit(fig)
    helmet(fig)
    pack(fig)
    rig = fig.build("OsheneEVA")
    rig.mats = mats
    rig.face()
    n = 0
    for p, fz in PODS:
        sx = 1 if p[0] > 0 else -1
        for d in ((sx, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, fz)):
            n += 1
            d = Vector(d)
            q = Matrix.Rotation(math.pi, 3, "Z") if d.y > .9 else Vector((0, -1, 0)).rotation_difference(d).to_matrix()
            rig.mark(f"RCS_{n:02d}", "chest", Matrix.Translation(Vector(p) + d * .050) @ q.to_4x4(), .03)
    rig.mark("Tether", "hips", Matrix.Translation(crew.surf(TORSO, 1.115, math.radians(-90), .03)))
    for tag, sx in (("L", 1), ("R", -1)):
        rig.mark(f"Lamp_{tag}", "head", Matrix.Translation((sx * .128, -.122, 2.050)))
    shield = sun_shield(rig)
    lo, hi = 0.0, 2.12                     # simple upright capsule for the game
    pts = [Vector((r * math.cos(TAU * k / 10), .06 + r * math.sin(TAU * k / 10), z)) for z, r in ((lo, .16), (lo + .12, .32), (hi - .14, .32), (hi, .14)) for k in range(10)]
    capsule = kit.convex("Collision_Suit", rig.arm, pts)
    kit.unwrap(capsule)
    rig.grips()
    rig.clip("EVA_Float", [(1 + 10 * i, drift(i / 24)) for i in range(25)])
    rig.clip("EVA_Walk", [(1 + i, walk(i / WALK)) for i in range(0, WALK + 1, 2)])
    rig.clip("EVA_Reach", [(1, drift(0)), (24, grab(1, 0)), (34, grab(1, .3)), (46, grab(1, 1)), (60, grab(1, 1))])
    return rig, shield


def head_room(rig):
    """Smallest gap between the head, in every mouth shape and expression, and anything of the suit."""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    rig.pose(0)
    bpy.context.view_layer.update()
    me = rig.bodies[0].data
    names = [m.name.split(".")[0] for m in me.materials]
    parts = {}
    for p in me.polygons:
        parts.setdefault(names[p.material_index], []).append(tuple(p.vertices))
    trees = {n: BVHTree.FromPolygons([v.co.copy() for v in me.vertices], f) for n, f in parts.items()}
    keys = rig.head.data.shape_keys.key_blocks
    out = {}
    for k in keys:
        for d in k.data:
            if d.co.z > 1.70:
                for n, t in trees.items():
                    hit = t.find_nearest(d.co, .2)
                    if hit[0] is not None and hit[3] < out.get(n, (9,))[0]:
                        out[n] = (hit[3], k.name, round(d.co.z, 3))
    print("CHECK head room (mm):", {n: (round(a * 1000, 1), b, c) for n, (a, b, c) in out.items()})


def check(rig):
    """Boot slip, thrust authority of the pack, and whether any jet crosses the suit."""
    import numpy as np
    from mathutils.bvhtree import BVHTree
    speed = 2 * STEP / (DUTY * WALK / 30)
    worst = 0
    for i in range(0, WALK, 2):
        rig.pose(0, **walk(i / WALK))
        bpy.context.view_layer.update()
        for tag, phase in (("L", 0), ("R", .5)):
            u = (i / WALK + phase) % 1
            if u < DUTY - .001:
                p = rig.arm.pose.bones[f"foot_{tag}"].head
                a = BONES[f"foot_{tag}"][0]
                worst = max(worst, (p - Vector((a.x, a.y - STEP + 2 * STEP * u / DUTY, a.z))).length)
    print(f"CHECK walk: ground speed {speed:.2f} m/s, largest boot slip {worst * 1000:.1f} mm")
    rig.pose(0)
    bpy.context.view_layer.update()
    me = rig.bodies[0].data
    t = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    com = Vector((0, .055, 1.27))
    cols, crossed = [], []
    for name, ob in rig.marks.items():
        if name.startswith("RCS"):
            m = ob.matrix_world
            d = (m.to_3x3() @ Vector((0, -1, 0))).normalized()
            if t.ray_cast(m.translation + d * .01, d)[0]:
                crossed.append(name)
            cols.append([*(-d), *((m.translation - com).cross(-d) / .3)])
    A = np.array(cols).T
    miss = 0
    for ax in range(6):
        for s in (1, -1):
            b = np.zeros(6)
            b[ax] = s
            x, k = np.zeros(A.shape[1]), 1 / np.linalg.norm(A, 2) ** 2
            for _ in range(20000):
                x = np.maximum(x - k * A.T @ (A @ x - b), 0)
            miss = max(miss, np.linalg.norm(A @ x - b))
    print(f"CHECK pack: {A.shape[1]} jets, worst miss {miss:.4f}, jets crossing the suit: {crossed}")


def main():
    kit.VIEWS[:] = [v for v in kit.VIEWS if v != "check"]
    rig, shield = make_suit()
    print("BUILD suit triangles", kit.triangles([*rig.bodies, shield]), "materials", len(rig.mats))
    for t in shield.animation_data.nla_tracks:
        t.mute = False
    crew.export_figure(rig, "oshene_eva.glb", 241)
    if "check" in kit.ARGS:
        head_room(rig)
        check(rig)
    cam = crew.studio()
    kit.show()
    for name, az in (("22_eva_front", 24), ("23_eva_back", 208)):
        if not kit.VIEWS or name in kit.VIEWS:
            rig.show()
            rig.pose(0, **crew.stand())
            kit.aim(cam, az, 4, 5.1, (0, .02, 1.06))
            kit.shoot(name)
    if "test_head" in kit.VIEWS:
        rig.show()
        rig.pose(0, **crew.stand())
        for name, az in (("test_head", 20), ("test_belt", 30)):
            kit.aim(cam, az, 4, 1.9, (0, 0, 1.80 if name == "test_head" else 1.08))
            kit.shoot(name)
    if not kit.VIEWS or "24_eva_spacewalk" in kit.VIEWS:
        spacewalk(rig, cam)
    print("BUILD OK")


def spacewalk(rig, cam):
    """Outside the real ship at true scale, beside Airlock_01."""
    for o in list(bpy.data.objects):
        if o.type == "LIGHT" or o.name.startswith("StudioFloor"):
            bpy.data.objects.remove(o)
    bpy.data.objects.remove(cam)
    cam = kit.space_scene()
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(kit.HERE, "still_reckoning.glb"))
    for o in set(bpy.data.objects) - before:
        if o.name.startswith(("Collision_", "Trigger_")):
            o.hide_render = True
        if o.animation_data:
            o.animation_data.action = None
            for t in o.animation_data.nla_tracks:
                t.mute = not t.name.startswith("Airlock_01")
    scene.frame_set(60)
    bpy.context.view_layer.update()
    lock = next(o for o in bpy.data.objects if o.name.split(".")[0] == "Airlock_01").matrix_world
    out = (lock.to_3x3() @ Vector((0, -1, 0))).normalized()
    bow = Vector((0, -1, 0))               # people inside stand with their heads toward the bow
    side = bow.cross(out).normalized()
    rig.show()
    rig.pose(0, **grab(1, .8))
    face = -out                            # facing the hull
    up = (bow - face * bow.dot(face)).normalized()
    m = Matrix((up.cross(face) * -1, -face, up)).transposed().to_4x4()
    if m.determinant() < 0:
        m = Matrix((up.cross(face), -face, up)).transposed().to_4x4()
    m.translation = lock.translation + out * 1.25 - up * .85 + side * .9
    rig.arm.matrix_world = m
    c = m.translation + up * 1.1
    lamp = crew.area(c + out * 3 + up * 2 + side * 2.5, 160, 1.2, (1, .92, .8), c)
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    inside = lock.translation - out * 1.5 - up * .15       # stands in for the lights of the lock and the corridor behind it
    for at, e in ((inside + up * 1.1, 130), (inside - out * 2.9 + up * 1.0, 60)):
        crew.area(at, e, 1.4, (1, .86, .68), at - up)
    cam.data.lens = 34
    cam.location = c + out * 3.7 + side * 3.9 + up * .55
    look = (c - side * .55 - out * .4 - up * .12 - cam.location).normalized()
    right = look.cross(up).normalized()
    cam.matrix_world = Matrix.Translation(cam.location) @ Matrix((right, right.cross(look), -look)).transposed().to_4x4()
    kit.shoot("24_eva_spacewalk")


if __name__ == "__main__":
    main()
