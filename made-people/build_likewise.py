"""Builds the Likewise: androids who look nearly human and always show what they are.

    python ..\\tools\\run_blender.py build_likewise.py [crew civilian eva pack]
Writes raw/likewise_<name>.glb without body clips (run clips.py afterwards), likewise_pack.glb, and the skin tones of each.
Crew: 1.80 m, a short jacket with sleeves that stop above the wrists. Civilian: 1.74 m, a cardigan with the sleeves pushed up.
Eva: a light cover against dust and cold, with clear cuffs so the wrist lights still show, and a small thruster pack.
"""
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")]
from common import *
import numpy as np
from mathutils.bvhtree import BVHTree
import face_species
import head_model

ARM_DIR, SHOULDER = Vector((.643, 0, -.766)), Vector((.166, .005, 1.402))
WRIST = .503                                       # where the light sits, measured along the arm
NECK = Vector((0, .010, 0))


def bones(scale=1.0, visor=False):
    B = {"hips": ((0, 0, .96), (0, 0, 1.08), None), "spine": ((0, 0, 1.08), (0, 0, 1.26), "hips"), "chest": ((0, 0, 1.26), (0, .008, 1.48), "spine"),
         "neck": ((0, .008, 1.48), (0, .004, 1.56), "chest"), "head": ((0, .004, 1.56), (0, .004, 1.80), "neck")}
    for t, sx in (("L", 1), ("R", -1)):
        at = lambda q, sx=sx: (sx * (SHOULDER.x + ARM_DIR.x * q), SHOULDER.y, SHOULDER.z + ARM_DIR.z * q)
        B[f"shoulder_{t}"] = ((sx * .04, .005, 1.44), at(0), "chest")
        B[f"upper_arm_{t}"] = (at(0), at(.29), f"shoulder_{t}")
        B[f"forearm_{t}"] = (at(.29), at(.55), f"upper_arm_{t}")
        B[f"hand_{t}"] = (at(.55), at(.65), f"forearm_{t}")
        B[f"fingers_{t}"] = (at(.65), at(.73), f"hand_{t}")
        B[f"thigh_{t}"] = ((sx * .095, 0, .94), (sx * .102, -.004, .51), "hips")
        B[f"shin_{t}"] = ((sx * .102, -.004, .51), (sx * .108, .012, .09), f"thigh_{t}")
        B[f"foot_{t}"] = ((sx * .108, .012, .09), (sx * .112, -.14, .03), f"shin_{t}")
    if visor:
        B["visor"] = (tuple(HOOD), tuple(HOOD + Vector((0, 0, .10))), "head")
    return {k: (Vector(h) * scale, Vector(t) * scale, p) for k, (h, t, p) in B.items()}


def surf(rows, z, ang, grow=0.0):
    _, rx, ry, yc = at_z(rows, z)
    return Vector(((rx + grow) * math.cos(ang), yc + (ry + grow) * math.sin(ang), z))


def strip(m, rows, path, half, mat, bone, lift=.0026, sink=.002, part=None):
    """A thin band laid on the body. path: (angle in degrees from straight ahead, height)."""
    loops = []
    flat = [(math.radians(a) * at_z(rows, z)[1], z) for a, z in path]
    for i, (a, z) in enumerate(path):
        p, q = flat[max(i - 1, 0)], flat[min(i + 1, len(flat) - 1)]
        t = Vector((q[0] - p[0], q[1] - p[1])).normalized()
        n = Vector((-t.y, t.x)) * half
        at = lambda k, g: surf(rows, z + n.y * k, math.radians(a - 90) + n.x * k / at_z(rows, z)[1], g)
        loops.append([at(-1, -sink), at(-1, lift), at(1, lift), at(1, -sink)])
    return m.loops(loops, mat, bone, part=part)


def emblem(m, rows, deg, z, part=None):
    """The sign for "nearly equal": two small waves, one above the other."""
    for up in (-.0062, .0062):
        strip(m, rows, [(deg + math.degrees(.0175 * u / at_z(rows, z)[1]), z + up + .0034 * math.sin(math.pi * u)) for u in (i / 12 - 1 for i in range(25))], .0021, "Champagne", ["chest"], .0030, .003, part)


# ------------------------------------------------------------------ materials
def skin_light(color):
    """Skin with a soft light under it: the strength fades along the arm, so there is no edge to it."""
    m = material("Wrist light", color, 0, .6)
    im = bpy.data.images.new("wrist_light", 4, 128)
    px = np.ones((128, 4, 4), np.float32)
    d = (np.arange(128) + .5) / 128 * 2 - 1                                      # -1 to 1 over the lit stretch of arm
    glow = .92 * np.exp(-(d / .085) ** 4) + .26 * np.exp(-(d / .40) ** 2) - .26 * math.exp(-(1 / .40) ** 2)
    c = np.array(MINT)[None] * np.clip(glow, 0, 1)[:, None]
    px[..., :3] = np.where(c < .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)[:, None]
    im.pixels.foreach_set(px.ravel())
    im.pack()
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = im
    b = m.node_tree.nodes["Principled BSDF"]
    m.node_tree.links.new(t.outputs[0], b.inputs["Emission Color"])
    im2 = bpy.data.images.new("wrist_shade", 4, 128)                            # the skin itself is darker under the light, or fair skin would wash it out
    px[..., :3] = (1 - .72 * np.exp(-(d / .125) ** 4) - .24 * np.exp(-(d / .36) ** 2))[:, None, None]
    im2.pixels.foreach_set(px.ravel())
    im2.pack()
    t2, mix = m.node_tree.nodes.new("ShaderNodeTexImage"), m.node_tree.nodes.new("ShaderNodeMix")
    t2.image, mix.data_type, mix.blend_type = im2, "RGBA", "MULTIPLY"
    mix.inputs[0].default_value, mix.inputs[7].default_value = 1, (*color, 1)
    m.node_tree.links.new(t2.outputs[0], mix.inputs[6]), m.node_tree.links.new(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Emission Strength"].default_value = 1.25
    return m


LIT = .036                                         # half length of the lit stretch


def light_uv(ob, scale):
    """Runs the glow picture along both forearms."""
    me = ob.data
    ids = [i for i, m in enumerate(me.materials) if m.name.startswith("Wrist light")]
    uv = me.uv_layers[0].data
    for p in me.polygons:
        if p.material_index in ids:
            for li in p.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co / scale
                q = (Vector((abs(co.x), co.y, co.z)) - SHOULDER).dot(ARM_DIR)
                uv[li].uv = (.5, min(max((q - WRIST) / LIT / 2 + .5, .004), .996))


# ------------------------------------------------------------------ shared body parts
def forearm(m, d, o, t, skin="Skin", start=.36):
    """Bare forearm from inside the sleeve to the wrist, with the lit stretch as its own piece of skin."""
    row = lambda q: (q, lerp(.0335, .0245, smooth((q - .36) / .18)), lerp(.0305, .0205, smooth((q - .36) / .18)))
    a, b = WRIST - LIT, WRIST + LIT
    if start < a:
        m.tube(o, d, [row(lerp(start, a, i / 5)) for i in range(6)], skin, [f"forearm_{t}"], sides=20, per=1, cap=False)
    m.tube(o, d, [row(lerp(max(start, a), b, i / 8)) for i in range(9)], "Wrist light", [f"forearm_{t}"], sides=20, per=1, cap=False)
    m.blob(o + d * b, (.016, .0244, .0204), skin, [f"forearm_{t}"], Matrix((d, Y, d.cross(Y))).transposed().to_4x4(), u=20, v=10)      # closes the wrist when it bends


smooth = lambda x: (lambda q: q * q * (3 - 2 * q))(min(max(x, 0), 1))


def hand(m, d, o, t, mat="Skin", grow=0.0):
    H, F, g = [f"hand_{t}"], [f"hand_{t}", f"fingers_{t}"], grow
    m.tube(o, d, [(.530, .0245 + g, .0195 + g), (.565, .029 + g, .0175 + g), (.60, .038 + g, .0155 + g), (.64, .040 + g, .0135 + g), (.660, .036 + g, .010 + g)], mat, H, sides=20, per=3)
    for i, length in enumerate((.070, .080, .076, .060)):
        base = o + d * .650 + Vector((0, (-.029 + i * .0193) * (1 + 6 * g), 0))
        fan = (d + Vector((0, (i - 1.5) * .045, 0))).normalized()
        m.tube(base, fan, [(0, .0092 + g, .0092 + g), (length * .5, .0086 + g, .0086 + g), (length * .9, .0072 + g, .0070 + g), (length + g, .003 + g / 2, .003 + g / 2)], mat, F, sides=12, per=3)
    m.tube(o + d * .575 + Vector((0, -.022, 0)), (d + Vector((0, -.75, 0))).normalized(),
           [(0, .013 + g, .013 + g), (.03, .0115 + g, .011 + g), (.058, .0095 + g, .009 + g), (.068 + g, .004 + g / 2, .004 + g / 2)], mat, H, wide=Y.cross(d).normalized(), sides=12, per=3)


def sleeve(m, d, o, t, end, mat, cuff, roll=.0, grow=0.0):
    """A sleeve that stops well above the wrist. roll: thickness of a pushed-up cuff."""
    w = lambda q: lerp(.046, .040, smooth((q - .30) / .18)) + grow
    m.tube(o, d, [(-.050, .022, .020), (-.030, .044, .038), (0, .057 + grow, .050 + grow), (.05, .058 + grow, .052 + grow), (.14, .053 + grow, .049 + grow), (.24, .048 + grow, .046 + grow), (.29, .0465 + grow, .0455 + grow),
                  (.35, w(.35), w(.35) - .002), (end - .02, w(end), w(end) - .002), (end, w(end), w(end) - .002), (end, w(end) - .004, w(end) - .006), (end - .05, w(end) - .006, w(end) - .008)],
           mat, [f"shoulder_{t}", f"upper_arm_{t}", f"forearm_{t}"], sides=26, per=2)
    F = [f"forearm_{t}"]
    if roll:
        for i in range(2):
            m.ring(o + d * (end - .008 - i * .019), d, w(end) - .003, roll, cuff, F, sides=26, tall=1.35)
    else:
        m.tube(o, d, [(end - .016, w(end) - .004, w(end) - .006), (end - .015, w(end) + .0022, w(end) + .0002), (end + .001, w(end) + .0022, w(end) + .0002), (end + .002, w(end) - .004, w(end) - .006)], cuff, F, sides=26, per=1, cap=False)


def legs(m, sx, t, rows, mat, shoe, sole):
    m.stack(rows, mat, [f"thigh_{t}", f"shin_{t}"], x=sx * .104, sides=26, per=4)
    low = rows[0]
    m.stack([(low[0] + .03, low[1] - .010, low[2] - .010, low[3]), (low[0], low[1] - .005, low[2] - .005, low[3]), (low[0], low[1], low[2], low[3]), (low[0] + .001, low[1] + .001, low[2] + .001, low[3])],
            mat, [f"shin_{t}"], x=sx * .104, sides=26, per=1, cap=False)
    F = [f"foot_{t}"]
    m.stack([(.012, .046, .126, -.045), (.030, .047, .127, -.044), (.052, .045, .112, -.034), (.074, .043, .084, -.013), (.096, .040, .056, .008), (.112, .037, .047, .012)], shoe, F, x=sx * .108, sides=28)
    m.stack([(0, .045, .125, -.045), (.003, .049, .130, -.045), (.016, .049, .130, -.045), (.019, .045, .125, -.045)], sole, F, x=sx * .108, sides=28, per=1)
    m.stack([(.09, .034, .040, .012), (.24, .036, .042, .011)], sole, [f"shin_{t}"], x=sx * .106, sides=16, per=1)      # sock


def pelvis(m, mat, g=0.0):
    m.stack([(.842, .085, .062, .010), (.850, .128, .088, .009), (.872, .160 + g, .108 + g, .007), (.91, .176 + g, .122 + g, .005), (.96, .176 + g, .126 + g, .004), (1.03, .158 + g, .113 + g, .001)], mat, ["hips"], sides=40, per=3)


def collar(m, mat, radius=.061, low=1.488, top=1.524, back=.018, grow=0.0):
    loops = []
    for h, g in ((0, .004), (.35, .002), (.7, .003), (.93, .0045), (1, .003), (1, -.001), (.93, -.003), (.45, -.004)):
        loops.append([Vector(((radius + g + grow) * math.cos(a), NECK.y + (radius + g + grow) * 1.05 * math.sin(a), lerp(low, top + back * math.sin(a), h))) for a in (2 * math.pi * k / 40 for k in range(40))])
    m.loops(loops, mat, ["chest", "neck"], cap=False)


def coat_rule(co, w):
    """Hems follow the legs a little; clips.py asks movement.py to finish the job."""
    if "thigh_L" in w and "hips" in w:
        pull = min(max((.93 - co.z) / .19, 0), 1) * .55
        for b in ("thigh_L", "thigh_R"):
            w[b] *= pull
        if abs(co.x) > .03:
            w["thigh_R" if co.x > 0 else "thigh_L"] *= .1


JACKET = [(.880, .197, .147, .005), (.93, .190, .141, .004), (.99, .178, .130, .002), (1.06, .163, .117, 0), (1.12, .155, .110, 0), (1.22, .166, .117, -.002),
          (1.32, .182, .124, -.002), (1.40, .184, .115, .002), (1.445, .158, .095, .008), (1.485, .092, .073, .012), (1.505, .062, .062, .012)]
SKIRT = ["hips", "spine", "chest", "thigh_L", "thigh_R"]


def crew(m):
    J, S, T = "Mist cloth", "Sand cloth", "Deep blue"
    vs = m.stack(JACKET, J, SKIRT, sides=52, per=5)
    m.bm.verts.index_update()
    for f in {f for v in vs for f in v.link_faces}:                             # a sand yoke over the shoulders
        if f.calc_center_median().z > 1.395 and len(f.verts) == 4:
            f.material_index = SLOT[S]
    ring = lambda z0, z1, g, mat, b: m.loops([[surf(JACKET, z, 2 * math.pi * k / 52, q) for k in range(52)] for z, q in ((z0, -.004), (z0 + .001, g), (z1 - .001, g), (z1, -.004))], mat, b, cap=False)
    ring(.876, .902, .0030, T, SKIRT)
    ring(1.392, 1.398, .0022, T, ["chest"])
    strip(m, JACKET, [(13, .903 + (1.391 - .903) * i / 24) for i in range(25)], .0020, T, SKIRT, .0016)     # the closing seam, off centre
    collar(m, S)
    emblem(m, JACKET, -34, 1.318, part="Emblem")
    pelvis(m, "Slate cloth")
    for t, sx in (("L", 1), ("R", -1)):
        d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        sleeve(m, d, o, t, .425, J, T)
        forearm(m, d, o, t)
        hand(m, d, o, t)
        legs(m, sx, t, [(.064, .055, .067, .015), (.20, .055, .063, .010), (.40, .059, .065, .004), (.51, .061, .066, -.002), (.65, .071, .078, 0), (.80, .079, .092, .002), (.95, .060, .086, .002)], "Slate cloth", S, T)


TOP = [(.885, .186, .136, .005), (.93, .182, .133, .004), (.99, .172, .125, .002), (1.06, .160, .116, 0), (1.12, .156, .112, 0), (1.22, .163, .116, -.002), (1.32, .176, .120, -.002), (1.40, .178, .111, .002),
       (1.445, .153, .091, .008), (1.485, .089, .070, .012), (1.505, .062, .062, .012)]
CARDIGAN = [(.835, .222, .170, .006), (.88, .214, .162, .005), (.93, .206, .154, .004), (1.02, .190, .140, .002), (1.12, .178, .129, 0), (1.22, .181, .130, -.001), (1.32, .192, .134, -.001), (1.40, .191, .124, .003),
            (1.445, .165, .105, .009), (1.480, .106, .086, .013), (1.505, .080, .080, .013)]


def opening(z):
    """How far the cardigan stands open to each side of the middle, in degrees."""
    return float(np.interp(z, [.835, .95, 1.12, 1.30, 1.42, 1.47, 1.505], [27, 24, 25, 27, 38, 55, 74]))


def civilian(m, around=44, up=4, band=10, arms=None):
    C, T, K = "Rose knit", "Cream cloth", "Indigo cloth"
    m.stack(TOP, T, SKIRT, sides=48, per=4)
    collar(m, T, .0615, 1.488, 1.522, .012, .001)
    loops, edge = [], []
    for z, *_ in catmull(CARDIGAN, up):
        a0 = math.radians(-90 + opening(z))
        span = 2 * math.pi - 2 * math.radians(opening(z))
        angles = [a0 + span * k / around for k in range(around + 1)]
        loops.append([surf(CARDIGAN, z, a) for a in angles] + [surf(CARDIGAN, z, a, -.005) for a in reversed(angles)])
        edge.append((surf(CARDIGAN, z, a0, .001), surf(CARDIGAN, z, a0 + span, .001)))
    m.loops(loops, C, SKIRT)
    top = [surf(CARDIGAN, 1.505, math.radians(-90 + 74) + (2 * math.pi - 2 * math.radians(74)) * k / 14, .001) + Z * .010 * smooth(min(k, 14 - k) / 4) for k in range(1, 14)]
    path = [e[0] for e in edge] + top + [e[1] for e in reversed(edge)]               # one soft band up the front, round the neck and down again
    m.hose(path, .0105, "Rose band", SKIRT, per=1, sides=band)
    hem = [surf(CARDIGAN, .838, math.radians(-90 + 27) + (2 * math.pi - 2 * math.radians(27)) * k / around, -.001) for k in range(around + 1)]
    m.hose(hem, .0085, "Rose band", SKIRT, per=1, sides=8)
    pelvis(m, K, .002)
    m.detail = arms or m.detail
    for t, sx in (("L", 1), ("R", -1)):
        d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        sleeve(m, d, o, t, .405, C, "Rose band", .0085, .003)
        forearm(m, d, o, t, start=.34)
        hand(m, d, o, t)
        legs(m, sx, t, [(.085, .066, .074, .010), (.20, .066, .074, .008), (.40, .067, .074, .003), (.51, .068, .075, -.002), (.65, .076, .084, 0), (.80, .082, .096, .002), (.95, .061, .088, .002)], K, "Tan leather", T)


# ------------------------------------------------------------------ the cover
HOOD, HX, HY = Vector((0, -.004, 1.677)), .146, .172
COVER = [(.838, .095, .070, .010), (.847, .138, .100, .009), (.872, .172, .126, .007), (.93, .188, .146, .005), (1.02, .186, .142, .002), (1.12, .174, .132, 0), (1.22, .182, .136, -.001), (1.32, .197, .144, 0), (1.40, .198, .137, .003), (1.455, .172, .121, .007), (1.490, .126, .112, .008)]


def hood_point(az, el, grow=0.0, tilt=0.0):
    a, e = math.radians(az), math.radians(el)
    p = Vector((math.sin(a) * math.cos(e) * (HX + grow), -math.cos(a) * math.cos(e) * (HY + grow), math.sin(e) * (HY + grow)))
    return HOOD + Quaternion((1, 0, 0), math.radians(-tilt)) @ p


def shell(m, az, el, na, ne, mat, bone, grow=0.0, tilt=0.0, thick=.004, keep=None, part=None):
    """A piece of the hood with an inside and an outside."""
    P = lambda i, j, g: hood_point(lerp(*az, i / na), lerp(*el, j / ne), grow + g, tilt)
    inside = lambda i, j: 0 <= i < na and 0 <= j < ne and (keep is None or keep(lerp(*az, (i + .5) / na), lerp(*el, (j + .5) / ne)))
    vs, new = {}, []

    def v(i, j, g):
        if keep is not None:
            i %= na
        if (i, j, g) not in vs:
            vs[i, j, g] = m.bm.verts.new(P(i, j, g))
            new.append(vs[i, j, g])
        return vs[i, j, g]
    wrap = lambda i: i % na if keep is not None else i
    for i in range(na):
        for j in range(ne):
            if inside(i, j):
                quads = [[(i, j, 0), (i + 1, j, 0), (i + 1, j + 1, 0), (i, j + 1, 0)], [(i, j, -thick), (i, j + 1, -thick), (i + 1, j + 1, -thick), (i + 1, j, -thick)]]
                if not thick:
                    quads.pop()
                for ni, nj, a, b in () if not thick else ((wrap(i - 1), j, (i, j), (i, j + 1)), (wrap(i + 1), j, (i + 1, j), (i + 1, j + 1)), (i, j - 1, (i, j), (i + 1, j)), (i, j + 1, (i, j + 1), (i + 1, j + 1))):
                    if not inside(ni, nj):
                        quads.append([(*a, 0), (*b, 0), (*b, -thick), (*a, -thick)])
                for q in quads:
                    f = m.bm.faces.new([v(*c) for c in q])
                    f.material_index, f.smooth = SLOT[mat], True
    return m.own(new, bone, part)


AZ, LO, HI = 78, -36, 48                           # the clear front


def pack(m, at, nozzles, bone=("chest",)):
    """A small rounded pack: thrusters on four short arms, a tether at the hip. `at` is the middle of its front."""
    A, B, C, L = "Mist cover", "Sand cloth", "Champagne", "Clear light"
    c = list(bone)
    v = lambda x, y, z: at + Vector((x, y, z))
    row = lambda z, rx, ry, y=.050: (at.z + z, rx, ry, at.y + y)
    m.stack([row(-.165, .060, .022), row(-.158, .092, .038), (row(-.12, .112, .048)), row(0, .118, .052), row(.10, .112, .048), row(.140, .094, .038), row(.150, .060, .022)], A, c, x=at.x, sides=36, n=2.8)
    m.stack([row(.030, .1165, .0505), row(.031, .1215, .0555), row(.10, .1165, .0525), row(.142, .097, .041), row(.154, .062, .025)], B, c, x=at.x, sides=36, n=2.8, per=2)     # soft flap
    m.puck(v(0, .104, .028), Y, .0135, .014, C, c, .004, sides=20)
    m.rbox(v(0, .101, -.055), (.090, .010, .013), L, c, .004)
    r = v(.120, .046, -.150)
    m.puck(r, X, .030, .030, B, c, .006)
    m.puck(r + X * .018, X, .014, .010, C, c, .003, sides=16)
    end = v(.196, -.030, -.185)
    m.hose([r + Vector((.004, -.024, -.014)), r + Vector((.030, -.050, -.040)), end - Vector((.012, .004, 0))], .0045, B, c, per=5, sides=8)
    m.ring(end, Z, .015, .0040, C, c, sides=20)
    for sx in (-1, 1):
        for z, y, dirs in ((.150, .050, ((sx, 0, 0), (0, 0, 1), (0, -1, 0), (0, 1, 0))), (-.165, .078, ((sx, 0, 0), (0, 0, -1), (0, 1, 0)))):
            p = v(sx * .238, y, z)
            s = v(sx * .085, .050, .075 if z > 0 else -.095)
            m.hose([s, s.lerp(p, .5) + Vector((0, .010, .006 if z > 0 else -.004)), p], .0105, C, c, per=4, sides=10)
            m.blob(p, (.027, .027, .027), A, c, u=18, v=12)
            for q in dirs:
                q = Vector(q)
                m.tube(p + q * .020, q, [(0, .008, .008), (.020, .0135, .0135), (.0205, .0105, .0105), (.012, .006, .006)], C, c, sides=12, per=1)
                nozzles.append((p + q * .040, q))
    return end


def eva(m, nozzles):
    A, B, C, D, L = "Mist cover", "Sand cloth", "Champagne", "Deep blue", "Clear light"
    m.stack(COVER, A, ["hips", "spine", "chest"], sides=44, per=3)
    ring = lambda z0, z1, g, mat, b, n=44: m.loops([[surf(COVER, z, 2 * math.pi * k / n, q) for k in range(n)] for z, q in ((z0, -.004), (z0 + .001, g), (z1 - .001, g), (z1, -.004))], mat, b, cap=False)
    ring(1.060, 1.086, .0055, B, ["hips", "spine"])
    ring(1.270, 1.290, .0050, B, ["chest"])
    m.rbox(surf(COVER, 1.280, math.radians(-90), .006), (.034, .012, .030), C, ["chest"], .005)
    m.rbox(surf(COVER, 1.073, math.radians(-90), .006), (.034, .012, .030), C, ["hips", "spine"], .005)
    emblem(m, COVER, -28, 1.345)
    end = pack(m, LATCH, nozzles)
    # hood, clear front, neck
    seen = lambda az, el: abs(az) < AZ and LO < el < HI
    shell(m, (-180, 180), (-52, 87), 60, 27, A, ["head"], keep=lambda az, el: not seen(az, el))
    m.blob(hood_point(0, 90, -.001), (.012, .012, .004), A, ["head"], u=14, v=6)
    shell(m, (-AZ, AZ), (LO, HI), 26, 14, "Clear", ["head"], grow=-.0045, thick=0, part="ClearFront")
    path = [(a, LO) for a in range(-AZ, AZ + 1, 6)] + [(AZ, e) for e in range(LO + 6, HI + 1, 6)] + [(a, HI) for a in range(AZ - 6, -AZ - 1, -6)] + [(-AZ, e) for e in range(HI - 6, LO, -6)]
    loops = []
    for i, (az, el) in enumerate(path):
        c, n = hood_point(az, el, -.001), (hood_point(az, el) - HOOD).normalized()
        s = (hood_point(*path[(i + 1) % len(path)]) - hood_point(*path[i - 1])).normalized().cross(n).normalized()
        loops.append([c + s * (.0068 * math.cos(q)) + n * (.0062 * math.sin(q)) for q in (2 * math.pi * k / 8 for k in range(8))])
    m.loops(loops + [loops[0]], C, ["head"], cap=False)
    neck = lambda co: (lambda u: {"head": u, "neck": 4 * u * (1 - u) * .8 + .001, "chest": 1 - u})(smooth((co.z - 1.488) / .062))
    rows = [(1.466, .150, .124, .008), (1.484, .139, .122, .007), (1.500, .118, .116, .004), (1.512, .110, .120, 0), (1.526, .104, .117, -.002), (1.538, .103, .119, -.004), (1.552, .101, .117, -.004), (1.566, .098, .114, -.004)]
    m.stack(rows, B, neck, sides=40, per=3, cap=False)
    m.ring((0, .007, 1.484), Z, .138, .0062, C, ["chest"], squash=.88, sides=40)
    shell(m, (-80, 80), (-35, 47), 26, 13, "Shade", ["visor"], grow=.0135, tilt=112, thick=0, part="SunShade")
    for sx in (-1, 1):
        m.puck(HOOD + Vector((sx * (HX + .0125), 0, 0)), X, .024, .032, C, ["head"], .005, sides=24)
        m.tube(HOOD + Vector((sx * (HX + .026), .014, .028)), -Y, [(0, .008, .008), (.008, .0135, .0135), (.044, .0180, .0180), (.046, .0120, .0120)], B, ["head"], sides=16, per=1)
        m.puck(HOOD + Vector((sx * (HX + .026), -.032, .028)), Y, .0118, .004, L, ["head"], .001, sides=16)
    for t, sx in (("L", 1), ("R", -1)):
        d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        up, fore, arm = [f"upper_arm_{t}"], [f"forearm_{t}"], [f"shoulder_{t}", f"upper_arm_{t}", f"forearm_{t}"]
        m.tube(o, d, [(-.055, .030, .028), (-.030, .054, .048), (0, .066, .062), (.05, .066, .062), (.14, .061, .057), (.24, .057, .055), (.29, .056, .055), (.36, .054, .052), (.425, .047, .045), (.445, .043, .041)], A, arm, sides=24, per=2)
        for q in (.268, .290, .312):                                              # soft folds at the elbow
            m.ring(o + d * q, d, .0535, .0062, A, [f"upper_arm_{t}", f"forearm_{t}"], sides=24, rnd=6)
        m.tube(o, d, [(.118, .056, .052), (.119, .0655, .0615), (.141, .0650, .0605), (.142, .056, .052)], B, up, sides=24, per=1, cap=False)
        m.ring(o + d * .447, d, .0415, .0050, C, fore, sides=24)                   # clear cuff between two bands, so the light still shows
        m.tube(o, d, [(.445, .0405, .0385), (.500, .0385, .0365), (.545, .0370, .0350)], "Clear", fore, sides=24, per=2, cap=False, part="ClearCuffs")
        m.ring(o + d * .547, d, .0360, .0048, C, fore, sides=24)
        forearm(m, d, o, t, "Wrist light", .432)
        m.tube(o, d, [(.538, .030, .028), (.546, .0345, .0325), (.556, .0350, .0320), (.575, .034, .024), (.590, .036, .020)], B, [f"hand_{t}"], sides=20, per=2)
        hand(m, d, o, t, B, .0028)
        legs_ = [f"thigh_{t}", f"shin_{t}"]
        m.stack([(.14, .062, .070, .010), (.28, .066, .074, .008), (.40, .068, .075, .004), (.51, .069, .076, -.002), (.65, .080, .088, 0), (.80, .090, .104, .002), (.88, .086, .104, .003), (.95, .062, .088, .003)], A, legs_, x=sx * .104, sides=26, per=3)
        for z in (.488, .511, .534):
            m.ring((sx * .104, -.002, z), Z, .0665, .0065, A, legs_, squash=1.09, sides=26, rnd=6)
        m.stack([(.690, .075, .083, 0), (.691, .0875, .0955, 0), (.713, .0885, .0970, .001), (.714, .076, .084, .001)], B, [f"thigh_{t}"], x=sx * .104, sides=26, per=1, cap=False)
        F = [f"foot_{t}"]
        m.stack([(.024, .055, .137, -.043), (.045, .055, .136, -.042), (.070, .053, .118, -.030), (.095, .052, .090, -.010), (.120, .053, .067, .006), (.135, .053, .062, .009)], B, F, x=sx * .108, sides=28, per=3)
        m.stack([(.112, .052, .060, .010), (.124, .0665, .0755, .010), (.200, .0735, .0815, .010), (.215, .0735, .0815, .009), (.216, .058, .064, .009)], B, [f"shin_{t}"], x=sx * .105, sides=26, per=1, cap=False)
        m.stack([(0, .054, .137, -.043), (.004, .060, .143, -.043), (.025, .060, .143, -.043), (.029, .054, .137, -.043)], D, F, x=sx * .108, sides=28, per=1)
        for y in (-.110, .030):
            m.rbox((sx * .108, y, .0095), (.066, .026, .020), L, F, .004)           # magnets in the soles
    return end


LATCH = Vector((0, .142, 1.270))
KIND = {
    "crew": dict(tone="tan", scale=1.0, top=1.806, head=dict(hair=dict(front=45, thick=.011)), detail=.86),
    "civilian": dict(tone="fair", scale=.965, top=1.818, head=dict(width=.0755, jaw=.69, eyes=dict(w=.013), brows=dict(arch=1.9, thick=1.45), hair=dict(front=47, temple=33, thick=.0095, bun=.031, bun_el=40)), detail=.72),
    "eva": dict(tone="tan", scale=1.0, top=1.806, head=dict(hair=dict(front=45, thick=.011)), detail=.64),
}


def palette(kind, skin):
    reset()
    if kind != "eva":
        material("Skin", skin, 0, .6)
    skin_light(skin)
    if kind == "crew":
        material("Mist cloth", (.235, .36, .45), 0, .82), material("Sand cloth", (.56, .46, .33), 0, .82), material("Slate cloth", (.052, .062, .080), 0, .82)
        material("Deep blue", (.032, .070, .125), 0, .75), material("Champagne", (.66, .55, .40), .92, .3)
    elif kind == "civilian":
        material("Rose knit", (.46, .150, .115), 0, .88), material("Rose band", (.36, .105, .082), 0, .88), material("Cream cloth", (.68, .60, .47), 0, .82)
        material("Indigo cloth", (.050, .070, .150), 0, .82), material("Tan leather", (.28, .135, .062), 0, .6)
    else:
        material("Mist cover", (.40, .53, .60), 0, .66), material("Sand cloth", (.56, .46, .33), 0, .8), material("Champagne", (.66, .55, .40), .92, .3), material("Deep blue", (.032, .070, .125), 0, .7)
        material("Clear", (.25, .32, .36), 0, .05, alpha=.07), material("Shade", (.42, .27, .11), .55, .16, alpha=.72), material("Clear light", MINT, 0, .4, 1.3)


def tones(path):
    """Every skin tone of the species for this character, as the shared tools write them."""
    folder, info = path + "_tones", {}
    os.makedirs(folder, exist_ok=True)
    for t in face_species.TONES["likewise"]:
        s = face_species.dressed("likewise", t)
        mat, _ = head_model.palette("t", head_model.colors(s), False)
        im = next(n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
        im.filepath_raw, im.file_format = os.path.join(folder, t + ".png"), "PNG"
        im.save()
        info[t] = dict(face_picture=os.path.basename(folder) + f"/{t}.png", skin_linear=[round(c, 4) for c in s["skin"]], hair_linear=[round(c, 4) for c in s["hair"]])
    json.dump(info, open(path + ".tones.json", "w"), indent=1)


def clearance(head, pieces):
    """Least distance from any part of the head, in every mouth and face shape, to the inside of the cover."""
    verts, faces = [], []
    for p in pieces:
        base = len(verts)
        ids = {g.index for g in p.vertex_groups if g.name in ("head", "visor")}
        rigid = {v.index for v in p.data.vertices if sum(g.weight for g in v.groups if g.group in ids) > .97 and v.co.z > 1.40}
        verts += [v.co.copy() for v in p.data.vertices]
        faces += [tuple(i + base for i in f.vertices) for f in p.data.polygons if all(i in rigid for i in f.vertices)]
    tree = BVHTree.FromPolygons(verts, faces)
    worst = (9, "")
    for k in head.data.shape_keys.key_blocks:
        for q in k.data:
            if q.co.z > 1.55:
                near = tree.find_nearest(q.co)
                worst = min(worst, (near[3], k.name + " " + str([round(c, 3) for c in q.co])))
    print("CHECK cover clearance mm", round(worst[0] * 1000, 1), worst[1], flush=True)


def make(kind):
    k = KIND[kind]
    S = k["scale"]
    spec = face_species.dressed("likewise", k["tone"])
    spec["head"] = dict(spec["head"])
    for a, b in k["head"].items():
        spec["head"][a] = spec["head"].get(a, {}) | b if isinstance(b, dict) else b
    palette(kind, spec["skin"])
    m, nozzles = Model(k["detail"]), []
    end = dict(crew=crew, civilian=civilian).get(kind, lambda m: eva(m, nozzles))(m)
    B0 = bones(1, kind == "eva")
    arm, pieces = m.rig("Likewise" + dict(crew="", civilian="Civilian", eva="Cover")[kind], B0, coat_rule)
    if S != 1:                                                                   # a smaller person, the same skeleton
        for p in pieces:
            p.data.transform(Matrix.Scale(S, 4))
        arm.data.transform(Matrix.Scale(S, 4))
        select(arm)
        bpy.ops.object.mode_set(mode="EDIT"), bpy.ops.object.mode_set(mode="OBJECT")        # so bone-parented markers see the new size
    for p in pieces:
        light_uv(p, S)
    B = bones(S)
    H = spec["head"].get("height", .112)
    chin, top = 1.547 * S, k["top"] * S
    size = (top - chin) / (2 * H + spec["head"]["hair"]["thick"])
    low = 1.462 * S
    head = head_model.build("likewise", spec, floor=-(chin + H * size - low) / size)
    n = head_model.attach(head, arm, chin + 2 * H * size, chin, y=-.004 * S, hair_up=False)
    head.name = head.data.name = "Likewise_Head"
    extra = []
    for t, sx in (("L", 1), ("R", -1)):
        d = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z))
        g = (Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z)) + d * .628 + Vector((-sx * .766, 0, -.643)) * (.030 if kind != "eva" else .033)) * S
        e = node(f"Hand_{t}", g, arm, f"hand_{t}")
        e.matrix_world = Matrix.Translation(g) @ Matrix(((-d).cross(-Y), -d, -Y)).transposed().to_4x4()
        extra.append(e)
    if kind == "eva":
        clearance(head, pieces)
        extra += [node(f"RCS_{i + 1:02d}", p, arm, "chest", q) for i, (p, q) in enumerate(nozzles)] + [node("Tether", end, arm, "chest", (1, 0, 0))]
        extra += [node(f"Lamp_{t}", HOOD + Vector((sx * (HX + .026), -.038, .028)), arm, "head") for t, sx in (("L", 1), ("R", -1))]
    elif kind == "crew":
        extra.append(node("Pack", LATCH, arm, "chest"))
    extra.append(capsule("Collision_Suit" if kind == "eva" else "Collision_Body", .30 * S, 0, 1.80 * S, arm))
    out = os.path.join(HERE, "raw", f"likewise_{kind}.glb")
    obs = [arm, *pieces, head, *extra]
    select(*obs)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=True, export_animation_mode="NLA_TRACKS", export_morph=True, export_apply=False,
                              export_skins=True, export_optimize_animation_size=False)
    tris = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)
    print("BUILD OK", kind, "triangles", sum(tris(o) for o in [*pieces, head]), "of them head", tris(head), "materials", len({x.name for o in [*pieces, head] for x in o.data.materials}),
          "height", round(max(v.co.z for o in [*pieces, head] for v in o.data.vertices), 3), flush=True)
    tones(os.path.join(HERE, f"likewise_{kind}"))
    if nozzles:
        steer(nozzles)


def steer(nozzles):
    mass = Vector((0, .02, 1.05))
    A = np.array([[*-v, *((c - mass).cross(-v) / .4)] for c, v in nozzles]).T
    bad = []
    for axis, label in enumerate(("move X", "move Y", "move Z", "pitch", "roll", "yaw")):
        for sign in (1, -1):
            goal = np.zeros(6)
            goal[axis] = sign * .2
            x, step = np.zeros(A.shape[1]), 1 / np.linalg.norm(A, 2) ** 2
            for _ in range(15000):
                x = np.maximum(x - step * A.T @ (A @ x - goal), 0)
            if np.abs(A @ x - goal).max() > .01:
                bad.append(f"{label} {sign}")
    print("CHECK thrusters", bad or "all directions work", flush=True)


def loose_pack():
    palette("eva", (.2, .1, .05))
    m, nozzles = Model(), []
    end = pack(m, Vector((0, 0, 0)), nozzles)
    root = bpy.data.objects.new("LikewisePack", None)
    bpy.context.collection.objects.link(root)
    ob = m.mesh("Pack_Body")
    ob.parent = root
    select(ob)
    bpy.ops.object.material_slot_remove_unused()
    ex = [node(f"RCS_{i + 1:02d}", p, None, None, q, root) for i, (p, q) in enumerate(nozzles)] + [node("Tether", end, None, None, (1, 0, 0), root)]
    ex.append(cbox("Collision_Pack", (.50, .13, .36), (0, .050, 0), root))
    export(os.path.join(HERE, "likewise_pack.glb"), [root, ob, *ex])


if __name__ == "__main__":
    for kind in ARGS or ["crew", "civilian", "eva", "pack"]:
        loose_pack() if kind == "pack" else make(kind)
