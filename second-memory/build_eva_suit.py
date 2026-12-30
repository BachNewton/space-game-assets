"""Builds the Lorune spacewalk suit on the crew member's own head, hands and skeleton.

Run:  blender --background --factory-startup --python build_eva_suit.py -- [--final]
Needs build_character.py, build_ship.py and second_memory.blend beside it.

Writes lorune_eva.glb, lorune_eva.blend and renders/22 to 24. Metres, feet on the origin, facing -Y.
The modelling helpers, head, rig and pose solver are run straight from build_character.py's marked sections, so the
suit always matches the body. One bone is added: `visor`, which carries the sun shield.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FULL = "--final" in sys.argv
SOURCE = open(os.path.join(HERE, "build_character.py"), encoding="utf8").read()
RULE = "# " + "-" * 64 + " "


def section(start, stop):
    a = SOURCE.index(RULE + start) if start else 0
    return compile(SOURCE[a:SOURCE.index(stop, a)], f"build_character.py ({start or 'setup'})", "exec")


exec(section("", RULE + "clothing"))
for m, (name, color, metal, rough) in zip(MATS, (("Skin", (.43, .365, .29), 0, .6), ("Moss shell", (.105, .150, .052), .25, .45), ("Joint fabric", (.050, .056, .050), 0, .8),
                                                 ("Cream suit", (.60, .53, .39), 0, .75), ("Lilac light", (.36, .12, 1.0), 0, .5), ("Aged copper", (.50, .245, .135), .9, .35))):
    m.name = name
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = (*color, 1), metal, rough
MATS[4].node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (.36, .12, 1, 1)
MATS[4].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 2.2
MATS.append(material("Clear visor", (.55, .60, .70), 0, .04))
MATS[6].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .06
MATS[6].surface_render_method = "BLENDED"
SHELL, JOINT, SUIT, LIGHT, CLEAR = 1, 2, 3, 4, 6
C, RX, R = Vector((0, -.042, 1.558)), .186, .214                          # helmet centre and radii
BONES["visor"] = (C.copy(), C + X * .1, "chest")


def block(center, size, mat, bones, rot=None, soft=.22):
    """Rounded box: a sphere pushed out toward a cube."""
    geo = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=6, radius=1)
    m = Matrix.Translation(center) @ (rot or Matrix())
    for v in geo["verts"]:
        p = [math.copysign(abs(c) ** soft, c) if abs(c) > 1e-6 else 0 for c in v.co]
        v.co = m @ Vector((p[0] * size[0] / 2, p[1] * size[1] / 2, p[2] * size[2] / 2))
    for f in {f for v in geo["verts"] for f in v.link_faces}:
        f.material_index, f.smooth = mat, True
    owners.append((geo["verts"], bones))


def bellows(rows, folds, depth):
    """Pleats between the first and last row of a sleeve: rows are (distance, a, b)."""
    out = []
    for k in range(folds * 2 + 1):
        u = k / (folds * 2)
        t, a, b = (lerp(p, q, u) for p, q in zip(rows[0], rows[1]))
        g = depth if k % 2 else 0
        out.append((t, a + g, b + g))
    return out


def body_weights(p):
    s_, c = smooth(.94, 1.03, p.z), smooth(1.03, 1.16, p.z)
    return {"hips": 1 - s_, "spine": s_ * (1 - c), "chest": s_ * c}


# ---------------------------------------------------------------- torso
stack([(.800, .100, .085, .004), (.825, .140, .112, .002), (.88, .156, .124, .001), (.96, .152, .120, 0), (1.00, .146, .116, -.001)], SUIT, body_weights, sides=36, per=2)
stack([(1.00, .144, .114, -.001), (1.012, .152, .122, -.002), (1.026, .142, .112, -.003), (1.040, .152, .122, -.004), (1.054, .142, .112, -.005), (1.068, .152, .122, -.006), (1.08, .144, .114, -.007)],
      JOINT, body_weights, sides=36, per=1)
stack([(1.075, .150, .118, -.007), (1.095, .168, .132, -.008), (1.18, .180, .142, -.014), (1.26, .180, .140, -.022), (1.315, .160, .130, -.030), (1.345, .134, .126, -.038)], SHELL, ["chest"], sides=40, per=3)
stack([(.965, .160, .127, 0), (.970, .166, .133, 0), (.994, .166, .133, 0), (.999, .160, .127, 0)], SHELL, ["hips"], sides=36, per=1)       # tool belt
for a in (-150, -118, -62, -30, 30, 150):                                  # tool loops
    p = Vector((.170 * math.cos(math.radians(a)), .136 * math.sin(math.radians(a)), .982))
    block(p, (.022, .022, .052), COPPER, ["hips"], Matrix.Rotation(math.radians(a), 4, "Z"))
block(Vector((0, -.150, 1.185)), (.150, .040, .085), SUIT, ["chest"], Matrix.Rotation(math.radians(-5), 4, "X"))
for k in range(6):                                                         # chest controls: one large key for every finger
    block(Vector((-.055 + k * .022, -.172, 1.170)), (.016, .014, .022), COPPER if k % 2 else JOINT, ["chest"])
block(Vector((0, -.170, 1.205)), (.115, .010, .018), LIGHT, ["chest"])
for k in range(2):                                                         # the College's two offset pages
    block(Vector((.105 + k * .005, -.133 - k * .003, 1.262 - k * .012)), (.026, .012, .015), COPPER, ["chest"], Matrix.Rotation(math.radians(38), 4, "Z"))
TETHER = Vector((.118, -.112, .978))
ring = []
for k in range(17):
    a = 2 * math.pi * k / 16
    q = Vector((math.cos(a), 0, math.sin(a)))
    ring.append([TETHER + Vector((0, -.020, -.024)) + q * (.024 + .005 * math.cos(b)) + Y * (.005 * math.sin(b)) for b in [2 * math.pi * j / 8 for j in range(8)]])
skin(ring, COPPER, ["hips"], cap=False)
block(TETHER, (.030, .034, .026), JOINT, ["hips"])

# ---------------------------------------------------------------- limbs
for tag, sx in (("L", 1), ("R", -1)):
    o, d, palm = FRAMES[tag]
    up, fo = [f"upper_arm_{tag}"], [f"forearm_{tag}"]
    arm_ = up + fo
    blob(o + Vector((sx * .008, 0, .002)), (.074, .072, .070), SHELL, [f"shoulder_{tag}", *up])
    tube(o, d, bellows(((.045, .060, .058), (.105, .058, .056)), 3, .006), JOINT, up, per=1)
    tube(o, d, [(.100, .058, .056), (.112, .063, .060), (.20, .060, .057), (.225, .057, .054)], SUIT, up)
    tube(o, d, bellows(((.220, .055, .052), (.335, .054, .051)), 5, .006), JOINT, arm_, per=1)
    tube(o, d, [(.330, .055, .052), (.342, .060, .056), (.43, .057, .053), (.500, .053, .050)], SUIT, fo)
    tube(o, d, [(.496, .054, .051), (.500, .060, .057), (.522, .060, .057), (.527, .054, .051)], COPPER, fo, per=1)                          # wrist seal

    def glove(p, o=o, d=d, tag=tag):
        t = (p - o).dot(d)
        a, b, c = smooth(.530, .560, t), smooth(HAND - .008, HAND + .012, t), smooth(KNUCKLE - .010, KNUCKLE + .010, t)
        return {f"forearm_{tag}": 1 - a, f"hand_{tag}": a * (1 - b), f"fingers_{tag}": b * (1 - c), f"fingertips_{tag}": c}

    tube(o, d, bellows(((.522, .045, .042), (.565, .038, .032)), 2, .004), JOINT, glove, per=1)
    tube(o, d, [(.558, .037, .030), (.588, .045, .026), (.628, .054, .0235), (.662, .055, .019), (.682, .049, .013)], SUIT, glove, sides=24)
    tube(o + palm * -.018, d, [(.585, .024, .008), (.60, .034, .012), (.645, .036, .012), (.658, .026, .008)], SHELL, [f"hand_{tag}"])      # back-of-hand plate
    for i, length in enumerate((.092, .112, .120, .114, .094)):
        base = o + d * .662 + Y * (-.0440 + i * .0215)
        fan = (d + Y * ((i - 2) * .035)).normalized()
        tube(base, fan, [(-.006, .0108, .0112), (.014, .0114, .0114), (length * .46, .0104, .0104), (length * .52, .0110, .0110), (length * .92, .0088, .0088), (length, .004, .004)],
             SUIT, glove, sides=8, per=2)
    b0, b1, _ = BONES[f"thumb_{tag}"]
    td = (b1 - b0).normalized()
    tube(b0 - td * .010, td, [(0, .0160, .0160), (.034, .0142, .0136), (.066, .0118, .0114), (.088, .0098, .0094), (.098, .0040, .0040)], SUIT, [f"thumb_{tag}"],
         wide=td.cross(palm).normalized(), sides=12, per=2)
    leg = [f"thigh_{tag}", f"shin_{tag}"]
    hip = ["hips", f"thigh_{tag}"]
    x = sx * .086
    stack([(z, r_ + (.006 if k % 2 else 0), r_ + .008 + (.006 if k % 2 else 0), .002) for k, (z, r_) in enumerate(((.755, .080), (.775, .080), (.795, .081), (.815, .081), (.835, .080), (.855, .078)))],
          JOINT, hip, x=x, sides=24, per=1)
    stack([(.565, .066, .070, -.001), (.58, .074, .078, -.001), (.66, .078, .084, 0), (.74, .080, .087, .001), (.760, .078, .085, .002)], SUIT, leg[:1], x=x, sides=24, per=2)
    stack([(.415 + k * .0165, .062 + (.007 if k % 2 else 0), .066 + (.007 if k % 2 else 0), -.002) for k in range(11)], JOINT, leg, x=x, sides=24, per=1)
    block(Vector((x + sx * .002, -.064, .490)), (.082, .040, .105), SHELL, leg)                                                             # knee plate
    stack([(.215, .064, .070, .006), (.30, .066, .071, .003), (.39, .068, .072, 0), (.420, .063, .067, -.001)], SUIT, leg[1:], x=x, sides=24, per=2)
    foot = [f"shin_{tag}", f"foot_{tag}"]
    stack([(.200, .068, .073, .007), (.206, .073, .078, .007), (.228, .073, .078, .006), (.234, .068, .073, .006)], COPPER, leg[1:], x=x, sides=24, per=1)
    stack([(.026, .056, .128, -.040), (.060, .055, .118, -.032), (.090, .056, .092, -.010), (.120, .060, .072, .008), (.205, .066, .071, .007)], SHELL, foot, x=sx * .091, sides=28, per=3)
    stack([(0, .054, .126, -.041), (.006, .059, .132, -.041), (.028, .059, .132, -.041)], JOINT, [f"foot_{tag}"], x=sx * .091, sides=24, per=1)
    for y in (-.110, .035):                                                # magnet pads that show under the sole's edge
        stack([(.001, .063, .022, y), (.024, .063, .022, y)], COPPER, [f"foot_{tag}"], x=sx * .091, sides=20, per=1)
o, d, palm = FRAMES["L"]                                                   # wrist screen on the left forearm
rot = Matrix((d.cross(palm), d, palm * -1)).transposed()
if rot.determinant() < 0:
    rot = Matrix((palm.cross(d), d, palm * -1)).transposed()
block(o + d * .425 - palm * .056, (.062, .086, .020), SHELL, ["forearm_L"], rot.to_4x4())
block(o + d * .425 - palm * .066, (.044, .062, .008), LIGHT, ["forearm_L"], rot.to_4x4())

# ---------------------------------------------------------------- helmet: a deep shell behind, one clear bubble in front
stack([(1.330, .128, .124, -.038), (1.336, .142, .138, -.038), (1.362, .142, .138, -.039), (1.370, .130, .128, -.040)], COPPER, ["chest"], sides=44, per=1)
RIM = math.radians(94)


def globe(th, k, n, grow=0.0):
    """Point on the helmet, th measured from straight back, k round the front-to-back axis."""
    a = 2 * math.pi * k / n
    return C + Vector(((RX + grow) * math.sin(th) * math.cos(a), (R + grow) * math.cos(th), (R + grow) * math.sin(th) * math.sin(a)))


N = 36
ths = [.02 + (RIM - .02) * k / 11 for k in range(12)]
skin([[globe(t, k, N) for k in range(N)] for t in ths] + [[globe(t, k, N, -.012) for k in range(N)] for t in reversed(ths)], SHELL, ["chest"])
for t0, t1, grow in ((RIM - .045, RIM + .045, .006),):
    skin([[globe(t, k, N, g) for k in range(N)] for t, g in ((t0, -.004), (t0, grow), (t1, grow), (t1, -.013), (t0, -.013))], COPPER, ["chest"], cap=False)
ths = [RIM + (math.pi - .02 - RIM) * k / 9 for k in range(10)]
skin([[globe(t, k, N, -.004) for k in range(N)] for t in ths], CLEAR, ["chest"])
S0, S1, PSI = math.radians(56), math.radians(150), math.radians(66)       # sun shield, parked over the crown
loops = []
for i in range(15):
    phi = lerp(S0, S1, i / 14)
    psi = PSI * min(1, .72 + .28 * math.sin(math.pi * min(max(i / 14, .02), .98)) ** .5)
    row = lambda g: [C + Vector(((RX + g) * math.sin(q), -(R + g) * math.cos(q) * math.cos(phi), (R + g) * math.cos(q) * math.sin(phi))) for q in [lerp(-psi, psi, j / 20) for j in range(21)]]
    loops.append(row(.016) + row(.010)[::-1])
skin(loops, COPPER, ["visor"])
LAMPS = {}
for tag, sx in (("L", 1), ("R", -1)):
    blob(C + Vector((sx * (RX + .008), 0, 0)), (.018, .034, .034), COPPER, ["chest"])                                                     # shield pivots
    p = C + Vector((sx * (RX + .018), -.020, .078))
    tube(p, -Y, [(-.040, .012, .012), (-.030, .021, .021), (.034, .023, .023), (.040, .021, .021)], JOINT, ["chest"], wide=X, sides=16, per=1)
    tube(p, -Y, [(.036, .018, .018), (.044, .016, .016)], LIGHT, ["chest"], wide=X, sides=16, per=1)
    LAMPS[tag] = p + Vector((0, -.046, 0))

# ---------------------------------------------------------------- life support and thruster pack
def slab(rows, mat, wide=5.0):
    """Rounded pack: z, half width, half depth, y centre."""
    e = 2 / wide
    skin([[Vector((math.copysign(abs(math.cos(a)) ** e, math.cos(a)) * rx, yc + math.copysign(abs(math.sin(a)) ** e, math.sin(a)) * ry, z)) for a in [2 * math.pi * (k + .5) / 36 for k in range(36)]]
          for z, rx, ry, yc in catmull(rows, 2)], mat, ["chest"])


slab([(1.030, .110, .050, .185), (1.045, .140, .072, .186), (1.16, .152, .080, .190), (1.30, .150, .080, .190), (1.385, .138, .066, .188), (1.400, .110, .046, .186)], SHELL)
slab([(1.085, .156, .084, .190), (1.090, .158, .086, .190), (1.108, .158, .086, .190), (1.113, .156, .084, .190)], COPPER)
slab([(1.285, .154, .084, .190), (1.290, .156, .086, .190), (1.308, .156, .086, .190), (1.313, .154, .084, .190)], COPPER)
for x in (-.052, .052):
    block(Vector((x, .262, 1.198)), (.075, .040, .135), SUIT, ["chest"])
block(Vector((0, .270, 1.345)), (.150, .014, .016), LIGHT, ["chest"])
NOZZLES = []
for sx in (-1, 1):
    for sz, z in ((1, 1.385), (-1, .985)):
        pod = Vector((sx * .272, .205, z))
        tube(Vector((sx * .10, .195, z - sz * .055)), (pod - Vector((sx * .10, .195, z - sz * .055))), [(0, .020, .020), ((pod - Vector((sx * .10, .195, z - sz * .055))).length, .018, .018)],
             JOINT, ["chest"], wide=Y, sides=12, per=1)
        block(pod, (.066, .078, .078), SUIT, ["chest"])
        for v in ((0, 1, 0), (sx * (.30 if sz > 0 else -.10), -1, sz * .38), (sx * .15, .1, sz), (sx, .25, 0)):
            v = Vector(v).normalized()
            side = X if abs(v.x) < .8 else Z
            side = (side - v * side.dot(v)).normalized()
            tube(pod + v * .030, v, [(0, .010, .010), (.034, .019, .019), (.040, .017, .017)], COPPER, ["chest"], wide=side, sides=12, per=1)
            NOZZLES.append((pod + v * .072, v))

exec(section("mesh, armature, weights", RULE + "animation"))
body.name, mesh.name, arm.name = "LoruneEVA", "LoruneEVA", "LoruneEVARig"
exec(section("animation", "idle = clip("))


def attach(name, bone, loc, forward):
    """Empty fixed to a bone, -Y along `forward`."""
    f = Vector(forward).normalized()
    u = Z if abs(f.z) < .9 else Y
    s_ = (-f).cross(u).normalized()
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_type, ob.empty_display_size = "ARROWS", .06
    bpy.context.collection.objects.link(ob)
    ob.parent, ob.parent_type, ob.parent_bone = arm, "BONE", bone
    bpy.context.view_layer.update()
    ob.matrix_world = Matrix.Translation(loc) @ Matrix((s_, -f, s_.cross(-f))).transposed().to_4x4()
    return ob


extras = [bpy.data.objects["Hand_L"], bpy.data.objects["Hand_R"], attach("Tether", "hips", TETHER + Vector((0, -.020, -.048)), -Y)]
extras += [attach(f"Lamp_{t}", "chest", p, -Y) for t, p in LAMPS.items()]
extras += [attach(f"RCS_{n + 1:02d}", "chest", p, v) for n, (p, v) in enumerate(NOZZLES)]
cap = bmesh.new()                                                          # capsule-like collision
prof = [(.02, .01), (.20, .06), (.30, .20), (.31, .5), (.31, 1.35), (.27, 1.6), (.16, 1.74), (.02, 1.77)]
loops = [[cap.verts.new((r_ * math.cos(2 * math.pi * k / 12), .06 + r_ * math.sin(2 * math.pi * k / 12), z)) for k in range(12)] for r_, z in prof]
for a, b in zip(loops, loops[1:]):
    for k in range(12):
        cap.faces.new((a[k], a[(k + 1) % 12], b[(k + 1) % 12], b[k]))
cap.faces.new(loops[0]), cap.faces.new(loops[-1])
bmesh.ops.recalc_face_normals(cap, faces=cap.faces)
layer = cap.loops.layers.uv.new("UVMap")
for f in cap.faces:
    for l in f.loops:
        l[layer].uv = (math.atan2(l.vert.co.y, l.vert.co.x) / (2 * math.pi) + .5, l.vert.co.z / 2)
me = bpy.data.meshes.new("Collision_Suit")
cap.to_mesh(me)
ghost = material("Invisible collision", (0, 0, 0))
ghost.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0
me.materials.append(ghost)
hull = bpy.data.objects.new("Collision_Suit", me)
bpy.context.collection.objects.link(hull)
hull.parent, hull.hide_render = arm, True
extras.append(hull)


# ---------------------------------------------------------------- clips, all in place
def float_(k=0.0):
    """Neutral posture in free fall: knees and hips part bent, arms drifting forward."""
    t = {"spine": [(X, 3 + k)], "chest": [(X, 3 - k)], "head": [(X, 2 - k), (Z, 4 * k)],
         "upper_arm_L": [(Y, 6 + 3 * k), (X, -34 - 4 * k)], "upper_arm_R": [(Y, -6 + 3 * k), (X, -34 + 4 * k)], "forearm_L": [(X, -48 + 4 * k)], "forearm_R": [(X, -48 - 4 * k)],
         "thigh_L": [(X, -30 - 3 * k), (Y, -4)], "thigh_R": [(X, -24 + 3 * k), (Y, 4)], "shin_L": [(X, 44 + 4 * k)], "shin_R": [(X, 38 - 4 * k)], "foot_L": [(X, 14)], "foot_R": [(X, 14)]}
    return dict(turns=t, curl={"L": (24, 26, 12), "R": (24, 26, 12)})


def walk(l, r_, lift_l=0, lift_r=0, sway=0.0, drop=-.02):
    """Leg swing in degrees, positive forward. The planted sole stays flat; the lifting one peels off heel first."""
    t = {"spine": [(X, 5)], "chest": [(Z, sway * 4)], "hips": [(Z, -sway * 4)], "head": [(X, 2)],
         "upper_arm_L": [(Y, 10), (X, r_ * -.7 - 8)], "upper_arm_R": [(Y, -10), (X, l * -.7 - 8)], "forearm_L": [(X, -30)], "forearm_R": [(X, -30)],
         "thigh_L": [(X, -l - lift_l * .5)], "thigh_R": [(X, -r_ - lift_r * .5)], "shin_L": [(X, lift_l)], "shin_R": [(X, lift_r)],
         "foot_L": [(X, l - lift_l * .3)], "foot_R": [(X, r_ - lift_r * .3)]}
    return dict(turns=t, curl={"L": (22, 24, 10), "R": (22, 24, 10)}, drop=(0, 0, drop))


def reach_(u, grip=0.0):
    a = float_()
    if u:
        a["reach"] = {"R": (Vector((-.26, -.30, 1.10)).lerp(Vector((-.265, -.400, 1.500)), u), (0, -.55, .83), (0, -.83, -.55), (-.9, .1, -.5))}
        a["turns"]["head"] = [(X, -10 * u)]
    a["curl"] = {"L": (24, 26, 12), "R": (lerp(10, 66, grip), lerp(10, 74, grip), lerp(-6, 34, grip))}
    return a


eva_float = clip("EVA_Float", [(1, float_()), (46, float_(1)), (91, float_(0)), (136, float_(-1)), (181, float_())])
eva_walk = clip("EVA_Walk", [(1, walk(17, -17, sway=1, drop=-.030)), (11, walk(4, -6, 0, 44, 0, -.004)), (21, walk(-17, 17, sway=-1, drop=-.030)), (31, walk(-6, 4, 44, 0, 0, -.004)), (41, walk(17, -17, sway=1, drop=-.030))])
eva_reach = clip("EVA_Reach", [(1, float_()), (22, reach_(1, 0)), (32, reach_(1, 1)), (60, reach_(1, 1))])
visor = clip("Visor_Close", [(1, {}), (30, dict(turns={"visor": [(X, 92)]}))])
for act, _ in (eva_float, eva_walk, eva_reach, visor):                     # the shield's clip moves only the shield, and nothing else moves it
    for fc in list(act.fcurves):
        if ('"visor"' in fc.data_path) != (act.name == "Visor_Close"):
            act.fcurves.remove(fc)

import build_ship as kit
kit.check_control("thruster pack", [((p - Vector((0, .06, 1.12))) * 4, v) for p, v in NOZZLES])
for t in arm.animation_data.nla_tracks:
    t.mute = False
face, tone = lorune_head.fit(arm, "mid", {"hair": {"long": 0, "bun": .020, "bun_el": -14}}, floor_z=1.325)      # the tail is pinned up under the helmet
lorune_head.skin_color(MATS, tone)
scene.frame_start, scene.frame_end = 1, 181
lorune_head.export(os.path.join(HERE, "lorune_eva.glb"), (arm, body, face, *extras))
print("SUIT triangles", lorune_head.triangles(body, face, *extras))
lorune_head.merge(body, face)
for t in arm.animation_data.nla_tracks:
    t.mute = True
mesh.calc_loop_triangles()
print("TRIANGLES suit", len(mesh.loop_triangles), "materials", len(mesh.materials), "most bones on a vertex", max(len(v.groups) for v in mesh.vertices), "nozzles", len(NOZZLES))

# ---------------------------------------------------------------- presentation, not exported
world = bpy.data.worlds.new("Studio")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (.42, .43, .45, 1)
studio = []


def studio_floor():
    """A plain mid-gray floor that curves up into a wall on every side, so no horizon shows."""
    rings, n = [(0.0001, 0), (5, 0), (6, .15), (7, .6), (7.8, 1.5), (8, 3), (8, 14)], 64
    pts = [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z) for r, z in rings for k in range(n)]
    faces = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(rings) - 1) for k in range(n)]
    me = bpy.data.meshes.new("Studio floor")
    me.from_pydata(pts, [], faces)
    me.shade_smooth()
    ob = bpy.data.objects.new("Studio floor", me)
    bpy.context.collection.objects.link(ob)
    gray = material("Floor", (.07, .072, .075), 0, 1)
    glow = gray.node_tree.nodes["Principled BSDF"].inputs        # mostly self-lit, so floor and wall read as one even gray
    glow["Emission Color"].default_value, glow["Emission Strength"].default_value = (.15, .154, .16, 1), 1
    glow["Specular IOR Level"].default_value = 0
    me.materials.append(gray)
    return ob


def area(loc, energy, size, color, target=(0, 0, 1.1)):
    d = bpy.data.lights.new("Area", "AREA")
    d.energy, d.size, d.color = energy, size, color
    o = bpy.data.objects.new("Area", d)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)
    studio.append(o)


area((-1.8, -2.6, 2.7), 130, 1.4, (1, .94, .86))
area((2.6, -1.6, 1.6), 45, 2, (.7, .85, 1))
area((1.2, 2.6, 2.6), 170, 1.2, (.75, .85, 1))
studio.append(studio_floor())
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
bpy.context.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.eevee.taa_render_samples = 48 if FULL else 16
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"


def shoot(name, loc, target, lens, act, f, size, up=Z, test=False):
    if test and FULL:
        return
    arm.animation_data.action, arm.animation_data.action_slot = act
    scene.frame_set(f)
    b = (Vector(loc) - Vector(target)).normalized()
    s_ = Vector(up).cross(b).normalized()
    cam.matrix_world = Matrix.Translation(loc) @ Matrix((s_, b.cross(s_), b)).transposed().to_4x4()
    cam.data.lens = lens
    scene.render.resolution_x, scene.render.resolution_y = size if FULL else [v // 2 for v in size]
    folder = os.path.join(HERE, "test-renders") if test else os.path.join(HERE, "renders")
    scene.render.filepath = os.path.join(folder, name + ".png")
    bpy.ops.render.render(write_still=True)


arm.animation_data.action, arm.animation_data.action_slot = eva_float
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "lorune_eva.blend"))
stand_act = clip("Suit_Stand", [(1, stand())], exported=False)
shoot("22_eva_front", (-1.05, -4.1, 1.30), (0, 0, .925), 71, stand_act, 1, (900, 1200))
shoot("23_eva_back", (1.9, 3.7, 1.55), (0, .05, .925), 70, stand_act, 1, (900, 1200))
shoot("eva_float", (-2.2, -3.4, 1.3), (0, -.05, .95), 60, eva_float, 46, (1000, 1200), test=True)
shoot("eva_walk", (-3.6, -1.6, 1.2), (0, 0, .9), 60, eva_walk, 11, (1000, 1200), test=True)
shoot("eva_reach", (-2.6, -2.6, 1.5), (0, -.2, 1.05), 60, eva_reach, 45, (1000, 1200), test=True)
shoot("eva_visor", (-.9, -1.9, 1.65), (0, -.05, 1.5), 74, visor, 30, (1000, 1000), test=True)

# ---- outside the ship, beside the first airlock, at true scale
for o in studio:
    bpy.data.objects.remove(o)
with bpy.data.libraries.load(os.path.join(HERE, "second_memory.blend")) as (src, dst):
    dst.objects = [n for n in src.objects if not n.startswith(("MarginNote", "Collision", "Trigger", "Camera", "Effects", "Shield", "Beam", "Torpedo", "Tractor"))
                   or n.startswith("BeamEmitter")]
    dst.worlds = ["Space"]
for o in dst.objects:
    if o is not None:
        bpy.context.collection.objects.link(o)
        for t in (o.animation_data.nla_tracks if o.animation_data else ()):
            t.mute = t.name != "Airlock_01_Open"
scene.world = dst.worlds[0]
scene.frame_set(1)
bpy.context.view_layer.update()
lock = bpy.data.objects["Airlock_01"].matrix_world.copy()
out, aft = -lock.to_3x3().col[1].normalized(), lock.to_3x3().col[2].normalized()
side = out.cross(aft)
from mathutils.bvhtree import BVHTree
skin_ = bpy.data.objects["Ribbon_Upper_Hull"]
tree = BVHTree.FromPolygons([skin_.matrix_world @ v.co for v in skin_.data.vertices], [p.vertices[:] for p in skin_.data.polygons])
spot = max((lock.translation + side * s_ * 1.7 for s_ in (-1, 1)), key=lambda p: -(p - bpy.data.objects["Grab_03"].matrix_world.translation).length)
hit, normal, *_ = tree.ray_cast(spot + out * 3, -out)
normal = normal if normal.dot(out) > 0 else -normal
fwd = (-aft - normal * (-aft).dot(normal)).normalized()                     # facing the bow, soles on the plating
arm.matrix_world = Matrix.Translation(hit + normal * .01) @ Matrix((normal.cross(fwd) * -1, -fwd, normal)).transposed().to_4x4()
if arm.matrix_world.determinant() < 0:
    arm.matrix_world = Matrix.Translation(hit + normal * .01) @ Matrix((normal.cross(fwd), -fwd, normal)).transposed().to_4x4()
eye = hit + normal * 2.5 + fwd * 5.2 + (hit - lock.translation).normalized() * 2.6
shoot("24_eva_spacewalk", eye, hit.lerp(lock.translation, .45) + normal * .85, 34, eva_walk, 41, (1600, 900), up=normal)
print("BUILD OK")
