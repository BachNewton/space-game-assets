"""Builds the Hallin spacewalk suit on the crew member's own body: hallin_eva.blend, hallin_eva.glb, renders 22 to 24.

Hard frost-white shells over a slate pressure garment, a six-sided helmet collar, a wide clear visor with the face inside,
a hexagonal life-support pack with sixteen small thrusters, and magnetic boots.
Clips, all in place: EVA_Float, EVA_Walk, EVA_Reach, Visor_Close.
Run through the fleet queue:  python ../tools/run_blender.py build_eva_suit.py [render numbers] [final]
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Matrix, Vector
from hallin import *
from kit import Stage, bring_in, corners, fresh, material, nnls, wanted

fresh(3)
scene = bpy.context.scene
SHELL, CLOTH, METAL, CORAL, LAMP, VISOR, SHADE = range(7)
fig = Figure("HallinSuit", [
    material("Frost shell", (.70, .69, .67), .2, .42), material("Slate pressure cloth", (.115, .113, .120), 0, .8),
    material("Slate metal", (.17, .168, .175), .92, .36), material("Coral red marking", (.58, .070, .050), .1, .5),
    material("Warm lamp", (1, .72, .42), 0, .5, 2.2, (1, .50, .16)), material("Clear visor", (.75, .72, .68), 0, .05, alpha=.10),
    material("Gold sun shield", (.62, .36, .14), .85, .18, alpha=.86)])
TRUNK = ["hips", "spine", "chest"]
BODY = [(.93, .200, .165, .004), (1.02, .232, .186, .004), (1.14, .230, .182, .002), (1.24, .236, .184, 0), (1.36, .268, .204, 0),
        (1.48, .272, .202, .002), (1.56, .238, .184, .004), (1.612, .190, .166, .004)]
SQ = 2.6
turn = lambda deg, axis: Matrix.Rotation(math.radians(deg), 4, axis)


def wrap(z0, z1, g, mat, bones, sides=40):
    """Closed band standing g proud of the body between two heights."""
    rows = ((z0, -.01), (z0, g * .7), (z0 + .008, g), (z1 - .008, g), (z1, g * .7), (z1, -.01))
    fig.loops([[surf(BODY, z, 2 * math.pi * k / sides, d, SQ) for k in range(sides)] for z, d in rows], mat, bones, cap=False)


# ---------------------------------------------------------------- torso
fig.stack(BODY, CLOTH, TRUNK, sides=40, per=3, square=SQ)
for z in (1.115, 1.150, 1.185, 1.220):                # waist bellows
    wrap(z, z + .026, .012, CLOTH, ["hips", "spine"])
wrap(1.262, 1.535, .026, SHELL, ["chest"])            # rigid chest shell
wrap(1.300, 1.352, .034, CORAL, ["chest"])
wrap(.985, 1.095, .024, SHELL, ["hips"])              # hip ring
wrap(1.028, 1.052, .032, METAL, ["hips"])
for x in (-.135, 0, .135):                            # tool loops on the belt
    p = surf(BODY, 1.0, math.radians(-90 + x * 260), .036, SQ)
    fig.ring(Matrix.Translation(p + Vector((0, 0, -.012))) @ turn(90, "Y"), .026, .006, METAL, ["hips"], 12, 6)
p = Vector((0, surf(BODY, 1.415, math.radians(-90), .026, SQ).y, 1.425))
fig.box(Matrix.Translation(p + Vector((0, -.020, 0))) @ turn(-10, "X"), (.215, .062, .120), SHELL, ["chest"], .012)       # chest controls
panel = Matrix.Translation(p + Vector((0, -.052, 0))) @ turn(-10, "X")
fig.box(panel @ Matrix.Translation((-.040, 0, .012)), (.095, .012, .060), LAMP, ["chest"], .003)
for x, z in ((.035, .028), (.075, .028), (.035, -.012), (.075, -.012)):
    fig.box(panel @ Matrix.Translation((x, -.002, z)), (.027, .018, .027), CORAL if z > 0 else METAL, ["chest"], .004)
fig.ring(Matrix.Translation((.150, surf(BODY, 1.285, math.radians(-58), .026, SQ).y - .006, 1.275)) @ turn(90, "X"), .030, .008, METAL, ["chest"], 16, 6)
TETHER = Vector((.150, surf(BODY, 1.285, math.radians(-58), .026, SQ).y - .02, 1.275))
for s in (-1, 1):                                     # harness from the pack
    pts = [surf(BODY, z, math.radians(-90 + s * a), .034, SQ) for z, a in ((1.30, 46), (1.42, 44), (1.52, 42), (1.59, 44))]
    for a, b in zip(pts, pts[1:]):
        d = b - a
        fig.box(Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(), (.046, .014, d.length + .012), CLOTH, ["chest"], .003)

# ---------------------------------------------------------------- helmet, sized round the fur with the mouth wide open
C = Vector((0, .008, 1.840))
fig.ring(Matrix.Translation((0, .004, 1.618)), .176, .026, METAL, ["chest"], 36, 8, .96)              # neck seal
fig.ring(Matrix.Translation((0, .002, 1.648)), .172, .017, CORAL, ["head"], 36, 8, .98)


def dome(theta, phi, r):
    """Helmet surface: phi is measured from straight ahead, theta from the crown."""
    k = 1 + .035 * math.cos(6 * phi) * math.sin(theta) ** 4       # a hint of six sides
    return C + Vector((r * k * math.sin(theta) * math.sin(phi), -r * k * math.sin(theta) * math.cos(phi) * 1.04, r * 1.02 * math.cos(theta)))


def patch(phi0, phi1, th0, th1, r, mat, thick=0.0, nu=20, nv=12, part=None):
    grid = [[dome(math.radians(th0 + (th1 - th0) * j / nv), math.radians(phi0 + (phi1 - phi0) * i / nu), r) for j in range(nv + 1)] for i in range(nu + 1)]
    if thick:
        for row, i in zip(grid, range(nu + 1)):
            row += [dome(math.radians(th0 + (th1 - th0) * j / nv), math.radians(phi0 + (phi1 - phi0) * i / nu), r - thick) for j in range(nv, -1, -1)]
        fig.loops(grid, mat, ["head"], part=part)
    else:
        fig.loops(grid, mat, ["head"], cap=False, closed=False, part=part)


R, V0, V1, SIDE = .224, 38, 126, 74                   # visor opening: 38 to 126 degrees down, 74 either side
patch(SIDE, 360 - SIDE, 2, 148, R, SHELL, .014, 30, 14)            # back and sides
patch(-SIDE, SIDE, 2, V0, R, SHELL, .014, 20, 5)                   # brow
patch(-SIDE, SIDE, V1, 148, R, SHELL, .014, 20, 3)                 # chin
patch(-SIDE - 2, SIDE + 2, V0 - 2, V1 + 2, R - .007, VISOR, 0, 24, 12, part="VisorClear")
rim = [dome(math.radians(V0), math.radians(a), R + .003) for a in range(-SIDE, SIDE + 1, 8)] + \
      [dome(math.radians(t), math.radians(SIDE), R + .003) for t in range(V0 + 8, V1, 8)] + \
      [dome(math.radians(V1), math.radians(a), R + .003) for a in range(SIDE, -SIDE - 1, -8)] + \
      [dome(math.radians(t), math.radians(-SIDE), R + .003) for t in range(V1 - 8, V0, -8)]
frame = []
for i, p in enumerate(rim + rim[:1]):
    i %= len(rim)
    t, n = (rim[(i + 1) % len(rim)] - rim[i - 1]).normalized(), (p - C).normalized()
    b = t.cross(n)
    frame.append([p + n * (.008 * math.cos(a)) + b * (.010 * math.sin(a)) for a in (2 * math.pi * k / 6 for k in range(6))])
fig.loops(frame, METAL, ["head"], cap=False)
patch(-SIDE - 3, SIDE + 3, V0 - 3, 112, R + .024, SHADE, .005, 24, 10, part="SunShield")      # drawn closed, stowed below
for s in (-1, 1):
    hub = C + Vector((s * (R + .006), .004, .010))
    fig.tube(hub, (s, 0, 0), [(0, .046, .046), (.020, .044, .044), (.024, .030, .030)], METAL, ["head"], sides=18, per=1)
    lamp = C + Vector((s * (R + .040), .010, .058))   # lamps on the visor hubs, outside the sight line
    fig.tube(lamp + Vector((0, .055, 0)), (0, -1, -.06), [(0, .020, .020), (.012, .031, .031), (.078, .033, .033), (.084, .029, .029)], SHELL, ["head"], sides=14, per=1)
    fig.tube(lamp + Vector((0, -.027, -.004)), (0, -1, -.06), [(0, .026, .026), (.005, .024, .024)], LAMP, ["head"], sides=14, per=1)
LAMPS = {("L" if s > 0 else "R"): C + Vector((s * (R + .040), -.032, .053)) for s in (-1, 1)}

# ---------------------------------------------------------------- pack: a hexagonal case carrying air, power and thrusters
PACK = Matrix.Translation((0, .308, 1.380))
hexa = lambda r, y, k=1.0: [PACK @ Vector((r * math.cos(math.radians(60 * i + 30)) * .86, y, r * 1.18 * math.sin(math.radians(60 * i + 30)) * k)) for i in range(6)]
fig.loops([hexa(.255, -.115), hexa(.275, -.095), hexa(.275, .070), hexa(.235, .110)], SHELL, ["chest"], smooth=False)
fig.loops([hexa(.282, -.030), hexa(.284, -.026), hexa(.284, .010), hexa(.282, .014)], CORAL, ["chest"], cap=False, smooth=False)
fig.loops([hexa(.150, .105), hexa(.150, .120), hexa(.120, .128)], METAL, ["chest"], smooth=False)
for x in (-.055, .055):                               # recessed status lamps
    fig.box(PACK @ Matrix.Translation((x, .128, 0)), (.030, .012, .10), LAMP, ["chest"], .003)
jets = []
for s in (-1, 1):
    for z in (1, -1):                                 # four pods well clear of arms and helmet
        a, pod = PACK @ Vector((s * .20, .02, z * .20)), PACK @ Vector((s * .335, .02, z * .315))
        fig.tube(a, pod - a, [(0, .024, .024), ((pod - a).length, .020, .020)], METAL, ["chest"], sides=8, per=1)
        fig.box(Matrix.Translation(pod), (.072, .085, .072), SHELL, ["chest"], .012)
        for d in ((s, 0, 0), (0, 0, z), (0, 1, 0), (0, -1, 0)):
            d = Vector(d)
            fig.tube(pod + d * .030, d, [(0, .012, .012), (.030, .021, .021)], METAL, ["chest"], wide=(0, 0, 1) if not d.z else (1, 0, 0), sides=10, per=1)
            jets.append((pod + d * .062, d))
# ---------------------------------------------------------------- limbs: cloth with bellows at the joints, shells between
for tag in "LR":
    d, o = side(tag, ARM_DIR), side(tag, SHOULDER)
    up, fore, end = f"upper_arm_{tag}", f"forearm_{tag}", UPPER + FORE
    cuff = lambda t0, t1, r, mat, bone: fig.tube(o, d, [(t0, r - .014, r - .016), (t0 + .004, r, r - .003), (t1 - .004, r * .97, r * .96), (t1, r - .016, r - .018)], mat, [bone], sides=20, per=1)
    fig.tube(o, d, [(-.085, .050, .046), (-.05, .090, .080), (0, .106, .098), (.08, .100, .095), (.30, .084, .082), (.45, .078, .076), (end - .02, .066, .063)],
             CLOTH, [f"shoulder_{tag}", up, fore], sides=20)
    fig.ring(Matrix.Translation(o + d * .015) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(), .103, .016, METAL, [f"shoulder_{tag}", up], 24, 6)
    cuff(.055, .230, .112, SHELL, up)
    cuff(.105, .150, .117, CORAL, up)
    for q in (.265, .297, .329, .361, .393):
        cuff(q, q + .024, .095, CLOTH, up if q < .33 else fore)
    cuff(.425, .555, .092, SHELL, fore)
    out = d.cross(Vector((0, 1, 0))).normalized()
    out = out if out.z > 0 else -out
    fig.box(Matrix.Translation(o + d * .490 + out * .094) @ Matrix((d, Vector((0, 1, 0)), d.cross(Vector((0, 1, 0))))).transposed().to_4x4(), (.085, .062, .020), METAL, [fore], .004)
    fig.box(Matrix.Translation(o + d * .490 + out * .105) @ Matrix((d, Vector((0, 1, 0)), d.cross(Vector((0, 1, 0))))).transposed().to_4x4(), (.066, .044, .008), LAMP if tag == "L" else CORAL, [fore], .002)
    fig.tube(o, d, [(end - .075, .066, .064)] + [(end - .06 + .012 * k, .079 if k % 2 else .071, .076 if k % 2 else .068) for k in range(10)] + [(end + .055, .060, .046)],
             CLOTH, [fore, f"hand_{tag}"], sides=20, per=1)             # ribbed cuff that joins the two rings however the hand turns
    cuff(end - .050, end - .012, .090, METAL, fore)   # wrist seal
    cuff(end - .012, end + .016, .082, CORAL, f"hand_{tag}")
    fig.tube(o, d, [(end - .01, .060, .050), (end + .03, .060, .042), (end + .070, .070, .040), (end + .110, .071, .036), (end + .136, .060, .022)], CLOTH, [f"hand_{tag}"], sides=16)
    fig.box(Matrix.Translation(o + d * (end + .068) + out * .036) @ Matrix((d, Vector((0, 1, 0)), d.cross(Vector((0, 1, 0))))).transposed().to_4x4(), (.072, .100, .018), SHELL, [f"hand_{tag}"], .006)
    for f, length in zip((-.046, 0, .046), (.090, .100, .086)):
        fig.tube(o + d * (end + .112) + Vector((0, f, 0)), d + Vector((0, f, 0)), [(0, .0235, .0225), (length * .5, .0225, .0215), (length * .85, .0200, .0190), (length, .009, .009)],
                 CLOTH, [f"hand_{tag}", f"fingers_{tag}"], sides=10, per=2)
    fig.tube(o + d * (end + .030) + Vector((0, -.038, 0)), d + Vector((0, -.95, 0)), [(0, .027, .026), (.045, .025, .024), (.078, .021, .020), (.094, .009, .009)], CLOTH, [f"hand_{tag}"], wide=(0, 0, 1), sides=10, per=2)

    thigh, shin, foot, hx = f"thigh_{tag}", f"shin_{tag}", f"foot_{tag}", side(tag, HIP).x
    fig.stack([(.30, .080, .088, .010), (.45, .086, .094, .002), (.55, .092, .100, -.002), (.70, .104, .114, .002), (.86, .114, .130, .004), (1.0, .092, .118, .004)],
              CLOTH, [thigh, shin], x=hx * 1.10, sides=22, per=3)
    band = lambda z0, z1, rx, ry, y, mat, b: fig.stack([(z0, rx - .016, ry - .016, y), (z0 + .005, rx, ry, y), (z1 - .005, rx, ry, y), (z1, rx - .016, ry - .016, y)], mat, [b], x=hx * 1.12, sides=22, per=1)
    band(.665, .825, .118, .130, .002, SHELL, thigh)
    band(.735, .770, .123, .135, .002, CORAL, thigh)
    for z in (.455, .488, .521, .554, .587, .620):
        band(z, z + .025, .106, .114, -.001, CLOTH, shin if z < .54 else thigh)
    fig.box(Matrix.Translation((hx * 1.12, -.118, .545)) @ turn(4, "X"), (.115, .034, .125), SHELL, [thigh, shin], .012)        # knee guard
    band(.250, .425, .104, .113, .008, SHELL, shin)
    band(.196, .232, .100, .106, .010, METAL, shin)
    fig.stack([(.030, .080, .172, -.046), (.050, .083, .176, -.046), (.085, .080, .158, -.034), (.125, .076, .122, -.010), (.170, .080, .098, .010), (.215, .084, .092, .010)],
              SHELL, [shin, foot], x=hx * 1.14, sides=22, per=2)
    fig.stack([(0, .084, .176, -.046), (.006, .092, .184, -.046), (.030, .092, .184, -.046), (.036, .080, .172, -.046)], METAL, [foot], x=hx * 1.14, sides=22, per=1)       # magnet sole
    for y in (-.165, .055):
        fig.box(Matrix.Translation((hx * 1.14, y, .020)), (.176, .036, .022), CORAL, [foot], .004)

arm = fig.build()
head = talking_head(fig, "dark")
room, worst_key = 9, ""
for kb in head.data.shape_keys.key_blocks:            # every face shape, wide open mouth included, against the inside of the visor
    for v in kb.data:
        p = v.co - C
        q = Vector((p.x, p.y / 1.04, p.z / 1.02))
        flat = math.hypot(q.x, q.y)
        k = 1 + .035 * math.cos(6 * math.atan2(q.x, -q.y)) * (flat / q.length) ** 4
        gap = (R - .014) * k - q.length if v.co.z > 1.67 else .150 - math.hypot(v.co.x, v.co.y)
        if gap < room:
            room, worst_key = gap, kb.name
print(f"CHECK helmet: least room round the head {room * 1000:.0f} mm in {worst_key}", "OK" if room > .005 else "FAIL")
for name, bone, at, out in [("Tether", "chest", TETHER, (0, -1, 0))] + [(f"Lamp_{t}", "head", p, (0, -1, -.06)) for t, p in LAMPS.items()] + \
        [(f"RCS_{i + 1:02d}", "chest", p, d) for i, (p, d) in enumerate(jets)]:
    fig.node(name, bone, at, Vector(out).to_track_quat("-Y", "Z").to_matrix())
A = np.array([[*-d, *((p - Vector((0, .05, 1.15))).cross(-d) / .4)] for p, d in jets]).T
worst = max(nnls(A, s * np.eye(6)[i]) for i in range(6) for s in (1, -1))
print(f"CHECK suit thrusters: {len(jets)}, worst residual {worst:.1e}", "OK" if worst < 1e-6 else "FAIL")
bm = bmesh.new()
for z, r in ((.34, .34), (1.68, .34)):
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=r, matrix=Matrix.Translation((0, .06, z)))
hull = bmesh.ops.convex_hull(bm, input=bm.verts)
bmesh.ops.delete(bm, geom=[g for g in hull["geom_interior"] if isinstance(g, bmesh.types.BMVert)], context="VERTS")
mesh = bpy.data.meshes.new("Collision_Suit")
bm.to_mesh(mesh)
bm.free()
capsule = bpy.data.objects.new("Collision_Suit", mesh)
bpy.context.collection.objects.link(capsule)
capsule.parent, capsule.hide_render, capsule.display_type = arm, True, "WIRE"

# ---------------------------------------------------------------- clips
shade = next(o for o in fig.pieces if o.name == "SunShield")
down = [v.co.copy() for v in shade.data.vertices]     # the shield turns about the helmet's ear hubs, up over the crown
stowed = lambda p, deg: C + Matrix.Rotation(math.radians(-deg), 3, "X") @ (p - C)
for v, p in zip(shade.data.vertices, down):
    v.co = stowed(p, 72)
shade.shape_key_add(name="Basis")
steps = []
for i, deg in enumerate((54, 36, 18, 0)):             # stages of the turn, so it swings round instead of cutting through
    key = shade.shape_key_add(name=f"Shield_{i + 1}")
    for k, p in zip(key.data, down):
        k.co = stowed(p, deg)
    steps.append(key)
closed = steps[-1]


def floating(t):
    s, c = math.sin(2 * math.pi * t), math.cos(2 * math.pi * t)
    out = {"move": (0, 0, .015 * s), "chest": [((1, 0, 0), 5 + 2 * s)], "head": [((1, 0, 0), -4 - 2 * c), ((0, 0, 1), 5 * s)], "curl_L": 28 + 5 * c, "curl_R": 28 - 5 * s}
    for tag, k in (("L", 1), ("R", -1)):
        out["arm_" + tag] = (side(tag, (.520 + .02 * s, -.300 + k * .02 * c, 1.230 + k * .025 * s)), side(tag, (.7, .4, -.6)), side(tag, (.20, -.9, -.25)), side(tag, (-.6, 0, -.7)))
        out["leg_" + tag] = (side(tag, (.200, .200 + k * .035 * s, .185 + k * .02 * c)), side(tag, (.25, -1, .1)), 24 + k * 3 * c)
    return out


def walking(t):
    """One foot always clamped flat; the other peels off heel first, swings low and is set down whole."""
    out = {"move": (.028 * math.cos(2 * math.pi * (t - .22)), 0, -.045), "chest": [((1, 0, 0), 7)], "head": [((1, 0, 0), -4)], "curl_L": 24, "curl_R": 24}
    for tag, at in (("L", t % 1), ("R", (t + .5) % 1)):
        if at < .6:
            y, lift, toe = -.20 + .40 * at / .6, 0, 0
        else:
            u = (at - .6) / .4
            e = u * u * (3 - 2 * u)
            y, lift, toe = .20 - .40 * e, .085 * math.sin(math.pi * u), 26 * math.sin(math.pi * min(u * 1.6, 1)) * (1 - u)
        out["leg_" + tag] = (side(tag, (.150, .015 + y, .105 + lift + .10 * math.sin(math.radians(toe)))), side(tag, (.12, -1, .1)), toe)
        swing = math.sin(2 * math.pi * (at + .05))
        out["arm_" + tag] = (side(tag, (.470, -.170 + .10 * swing, 1.050)), side(tag, (.6, .7, -.2)), side(tag, (.05, -.55, -.85)), side(tag, (-1, 0, .1)))
    return out


def reaching(u, grip=0.0):
    out, f = floating(0), lambda a, b: tuple(x + (y - x) * u for x, y in zip(a, b))
    out["arm_R"] = (Vector(f((-.520, -.300, 1.230), (-.260, -.560, 1.700))), (-.8, .2, -.6), f((-.20, -.9, -.25), (0, -.75, .65)), f((.6, 0, -.7), (0, -.65, -.75)))
    out["curl_R"] = 28 - 20 * u + 80 * grip
    out["chest"] = [((1, 0, 0), 5), ((0, 0, 1), 10 * u)]
    out["head"] = [((1, 0, 0), -4 - 10 * u), ((0, 0, 1), -6 * u)]
    return out


fig.clip("EVA_Float", [(1 + 10 * i, floating(i / 12)) for i in range(13)])
fig.clip("EVA_Walk", [(1 + 3 * i, walking(i / 16)) for i in range(17)])
fig.clip("EVA_Reach", [(1, reaching(0)), (22, reaching(1)), (30, reaching(1, .75)), (45, reaching(1, .8))])
keys = shade.data.shape_keys
keys.animation_data_create()
keys.animation_data.action = bpy.data.actions.new("Visor_Close")
for i in range(5):
    for j, kb in enumerate(steps):
        kb.value = float(j == i - 1)
        kb.keyframe_insert("value", frame=1 + 6 * i)
act, slot = keys.animation_data.action, keys.animation_data.action_slot
for fc in act.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = "LINEAR"
track = keys.animation_data.nla_tracks.new()
track.name = "Visor_Close"
strip = track.strips.new("Visor_Close", 1, act)
if strip.action_slot is None:
    strip.action_slot = slot
keys.animation_data.action = None
closed.value = 0

tracks = [*arm.animation_data.nla_tracks, track]
for t in tracks:
    t.mute = False
bpy.ops.object.select_all(action="DESELECT")
for ob in (arm, capsule, *fig.pieces, *fig.nodes):
    ob.select_set(True)
scene.frame_start, scene.frame_end = 1, 121
face_clips(fig, True)
if wanted("glb"):
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, "hallin_eva.glb"), export_format="GLB", use_selection=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_apply=False, export_extras=True)
    write_tones(os.path.join(HERE, "hallin_eva.glb"))
face_clips(fig, False)
for t in tracks:
    t.mute = True
closed.value = 0
print("BUILD OK suit triangles", fig.triangles(), "of at most 45000")

# ---------------------------------------------------------------- renders
stage = Stage(lens=70)
stage.studio()
box = [Vector((x, y, z)) for x in (-.6, .6) for y in (-.35, .5) for z in (0, 2.10)]
rest = standing()
for tag in "LR":
    rest["arm_" + tag] = (side(tag, (.470, -.150, 1.010)), side(tag, (.6, .8, 0)), side(tag, (.05, -.25, -1)), side(tag, (-1, .1, 0)))
for name, view, key, rim in (("22_eva_front", (.45, -1, .08), (-.5, -1, .7), (.6, .9, .5)), ("23_eva_back", (-.6, 1, .16), (.5, 1, .7), (-.6, -.9, .5))):
    if wanted(name):
        fig.pose(rest)
        stage.person(view, key, rim, box)
        stage.shoot(name)
if wanted("walk"):                                    # working checks, not deliverables
    for i, (label, spec) in enumerate((("walk", walking(.78)), ("reach", reaching(1, .75)), ("float", floating(.2)))):
        fig.pose(spec)
        closed.value = 1.0 if label == "reach" else 0
        stage.person((.9, -.8, .1), (-.5, -1, .7), (.6, .9, .5), box)
        stage.shoot("check_" + label)
    closed.value = 0
if wanted("24_eva_spacewalk"):                        # at the port airlock, on the magnetic-boot route
    bpy.data.objects.remove(stage.floor)
    stage = Stage(lens=40)
    ship = bring_in("long_winter.glb")
    bpy.context.view_layer.update()
    lock = bpy.data.objects["Airlock_01"].matrix_world.copy()
    path = [bpy.data.objects[f"Walk_01_{i:02d}"].matrix_world.copy() for i in (7, 8)]
    n = -path[0].col[1].to_3d().normalized()
    fwd = (path[1].translation - path[0].translation).normalized() * -1
    fwd = (fwd - n * fwd.dot(n)).normalized()
    left = n.cross(-fwd).normalized() * -1
    at = path[0].translation + fwd * ((lock.translation - path[0].translation).dot(fwd) + 3.4)       # on the boot route, just ahead of the door
    x = (-fwd).cross(n).normalized()
    arm.matrix_world = Matrix.Translation(at) @ Matrix((x, -fwd, n)).transposed().to_4x4()
    fig.pose(walking(.78))
    print("CHECK spacewalk: up", [round(v, 2) for v in n], "forward", [round(v, 2) for v in fwd], "at", [round(v, 1) for v in at])
    for tr in (t for o in ship.children_recursive if o.animation_data for t in o.animation_data.nla_tracks):
        tr.mute = not tr.name.startswith("Airlock_01")
    scene.frame_set(45)
    fig.pose(walking(.78))
    mid = at + n * 1.05
    out = x if x.x > 0 else -x                        # stand off to the side, level with the walker, hull underfoot
    down = -out if (lock.translation - at).dot(out) > 0 else out
    cam = mid + fwd * 4.6 + down * -3.4 + n * .9
    look = (mid - fwd * 1.3 - n * .25 - cam).normalized()
    right = look.cross(n).normalized()
    stage.cam.data.lens = 34
    stage.cam.matrix_world = Matrix.Translation(cam) @ Matrix((right, right.cross(look), -look)).transposed().to_4x4()
    stage.light((.5, -.7, .9), (-.5, .9, .3), (1, -.4, .2))
    stage.point(lock.translation + n * .8, 40, size=.3)
    stage.point(mid + fwd * 3.2 + down * -1.2 + n * 1.6, 420, (1, .92, .84), .6)      # work light on the walker
    stage.point(mid + fwd * .5 + down * -4 + n * 2.5, 260, (.80, .88, 1), .8)
    stage.shoot("24_eva_spacewalk")
    for ob in [ship, *ship.children_recursive]:
        bpy.data.objects.remove(ob)
    arm.matrix_world = Matrix()
fig.pose(rest)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "hallin_eva.blend"))
print("BUILD OK done")
