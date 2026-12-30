"""Builds the Ombrey spacewalk suit on the crew member's own body and skeleton, rigged and animated.

Run through the fleet queue:  run_blender.py build_eva_suit.py [--draft] [--only 22_eva_front,...]
Writes ombrey_eva.blend, ombrey_eva.glb and renders 22 and 23. The walk comes from the fleet's shared movement tool.
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
import ombrey  # noqa: E402
from ombrey import *  # noqa: E402,F403
from build_ship import authority  # noqa: E402
import build_character  # noqa: E402

PALETTE = [("Suit weave", (.090, .007, .020), 0, .75), ("Suit shell", (.60, .53, .41), .2, .45), ("Joint rubber", (.035, .026, .028), 0, .7),
           next(m for m in build_character.PALETTE if m[0] == "Brass"), ("Visor", (.30, .27, .20), 0, .05, 0, .07), ("Suit light", (1.0, .60, .16), 0, .5, 3.0)]
WEAVE, SHELL, RUBBER, BRASS, GLASS, LIGHT = range(6)
PIVOT = Vector((0, .018, 1.765))                         # the sun shield turns about this line through the helmet
STOW = 92                                                # degrees between stowed on top and down over the visor
BONES["visor"] = (PIVOT, PIVOT + Vector((0, -.2, 0)), "head")
HELMET = [(1.548, .112, .124, .000, 2.6), (1.566, .136, .150, .000, 3.2), (1.61, .149, .167, 0, 3.8), (1.70, .154, .174, 0, 4.0), (1.79, .155, .175, 0, 4.0),
          (1.875, .150, .168, .002, 3.8), (1.930, .128, .144, .004, 3.4), (1.958, .086, .098, .006, 2.9), (1.966, .030, .036, .006, 2.4)]
SUIT = [(.835, .060, .080, .004, 2), (.850, .150, .130, .004, 2.2), (.885, .222, .186, .002, 2.4), (.95, .268, .222, -.002, 2.5), (1.06, .262, .220, -.006, 2.5),
        (1.17, .243, .200, -.006, 2.5), (1.28, .226, .176, -.004, 2.5), (1.37, .218, .158, -.001, 2.5), (1.44, .206, .144, .004, 2.4), (1.49, .178, .128, .008, 2.3),
        (1.525, .140, .130, .002, 2.3), (1.545, .118, .126, .000, 2.4)]
FRONT = -math.pi / 2


def cord(fig, pts, r, mat, bones, sides=6, wrap=False):
    """Round tube through world points."""
    pts = [Vector(p) for p in pts]
    n, loops = len(pts), []
    for i, p in enumerate(pts):
        a, b = (pts[i - 1], pts[(i + 1) % n]) if wrap else (pts[max(i - 1, 0)], pts[min(i + 1, n - 1)])
        t = (b - a).normalized()
        u = t.cross(Vector((0, .3, 1)) if abs(t.z) < .9 else Vector((1, 0, 0))).normalized()
        v = t.cross(u)
        loops.append([p + u * (r * math.cos(2 * math.pi * k / sides)) + v * (r * math.sin(2 * math.pi * k / sides)) for k in range(sides)])
    fig.loops(loops, mat, bones, wrap=wrap)


def panel(fig, rows, z0, z1, a0, a1, out, mat, bones, nz=8, na=12, thick=.02):
    """Hard plate that follows the body between two heights and two angles, with a closed edge."""
    loops = []
    for i in range(nz + 1):
        z = z0 + (z1 - z0) * i / nz
        t = min(i, nz - i) / nz
        trim = .10 * max(1 - t * 5, 0)
        ang = [a0 + trim + (a1 - a0 - 2 * trim) * k / na for k in range(na + 1)]
        loops.append([surf(rows, z, a, out) for a in ang] + [surf(rows, z, a, out - thick) for a in reversed(ang)])
    fig.loops(loops, mat, bones)


def helmet(fig):
    H = ["head"]
    seg, rows = 40, smooth_rows(HELMET, 3)
    grid = [[fig.bm.verts.new(ring_pt(rx, ry, yc, sq, 2 * math.pi * k / seg, z)) for k in range(seg)] for z, rx, ry, yc, sq in rows]
    fig.own([v for loop in grid for v in loop], H)
    lo, hi = min(i for i, r in enumerate(rows) if r[0] > 1.605), max(i for i, r in enumerate(rows) if r[0] < 1.885)
    wide = 9                                            # steps either side of the front that are glass
    mid = 3 * seg // 4
    for i in range(len(rows) - 1):
        for k in range(seg):
            f = fig.bm.faces.new((grid[i][k], grid[i][(k + 1) % seg], grid[i + 1][(k + 1) % seg], grid[i + 1][k]))
            f.smooth = True
            f.material_index = GLASS if lo <= i < hi and mid - wide <= k < mid + wide else SHELL
    fig.bm.faces.new(grid[-1]).material_index = SHELL
    edge = [grid[lo][k].co for k in range(mid - wide, mid + wide + 1)] + [grid[i][mid + wide].co for i in range(lo + 1, hi)]
    edge += [grid[hi][k].co for k in range(mid + wide, mid - wide - 1, -1)] + [grid[i][mid - wide].co for i in range(hi - 1, lo, -1)]
    cord(fig, [p.copy() for p in edge], .0085, BRASS, H, 8, True)
    # padded lining behind the head, so the shell never looks hollow
    lin = [(z, rx - .012, ry - .012, yc, sq) for z, rx, ry, yc, sq in HELMET[1:-1]]
    fig.loops([[surf(lin, z, a) for a in (math.radians(-8 + 196 * k / 20) for k in range(21))] for z in (1.60 + .30 * i / 8 for i in range(9))], RUBBER, H, cap=False, closed=False)
    for sx in (-1, 1):                                   # pivots, lamps
        c = Vector((sx * .153, PIVOT.y, PIVOT.z))
        fig.ring(c, Vector((sx, 0, 0)), [(.001, -.006), (.030, -.006), (.030, .016), (.024, .022), (.001, .022)], BRASS, H, 16)
        fig.block(Matrix.Translation((sx * .163, -.085, 1.872)), (.034, .075, .046), SHELL, H, .008)
        fig.ring(Vector((sx * .163, -.122, 1.872)), Vector((0, -1, 0)), [(.001, -.004), (.0150, -.004), (.0150, .004), (.001, .006)], LIGHT, H, 12, Vector((1, 0, 0)))
    # sun shield, stowed over the crown
    fig.part = "SunShield"
    turn = Matrix.Translation(PIVOT) @ Matrix.Rotation(math.radians(-STOW), 4, "X") @ Matrix.Translation(-PIVOT)
    loops = []
    for i in range(17):
        a = math.radians(-54 + 94 * i / 16)
        def at(x, r):
            return turn @ (PIVOT + Vector((x, -r * math.cos(a), r * math.sin(a))))
        out = [(-.1650, .180), (-.1650, .226), (-.158, .237), (.158, .237), (.1650, .226), (.1650, .180)]
        loops.append([at(x, r) for x, r in out] + [at(x * .970, r - (.006 if abs(x) < .16 else 0)) for x, r in reversed(out)])
    fig.loops(loops, BRASS, ["visor"])
    for s in (-1, 1):                                    # arms to the pivots
        arm = [turn @ (PIVOT + Vector((s * .1665, -r * math.cos(math.radians(a)), r * math.sin(math.radians(a))))) for r, a in ((.0, 0), (.08, -6), (.196, -6))]
        cord(fig, arm, .0075, SHELL, ["visor"])
    fig.part = None


def suit(fig):
    T3 = ["hips", "spine", "chest"]
    fig.stack(SUIT, WEAVE, T3, sides=36, per=2)
    fig.ring(Vector((0, 0, 1.532)), Vector((0, 0, 1)), [(.106, -.010), (.134, -.010), (.140, .000), (.134, .014), (.118, .020), (.106, .016)], BRASS, ["chest"], 48, Vector((0, 1, 0)))
    # soft neck seal, from inside the ring up into the helmet, so the head can turn and tilt without a gap
    fold = [(1.512, .104), *[(1.524 + .0085 * i, (.1035, .0985)[i % 2]) for i in range(12)], (1.626, .100)]
    fig.loops([[Vector((r * math.cos(2 * math.pi * k / 32), .002 + r * 1.06 * math.sin(2 * math.pi * k / 32), z)) for k in range(32)] for z, r in fold], RUBBER, ["chest", "neck", "head"], cap=False)
    panel(fig, SUIT, 1.17, 1.475, FRONT - .92, FRONT + .92, .016, SHELL, ["spine", "chest"], na=10)                       # breastplate
    panel(fig, SUIT, 1.17, 1.475, -FRONT - .92, -FRONT + .92, .016, SHELL, ["spine", "chest"], na=10)
    for s in (0, math.pi):
        panel(fig, SUIT, .905, 1.03, FRONT + s - 1.15, FRONT + s + 1.15, .012, SHELL, ["hips"], 5, 14)                    # hip plates
    fig.loops([[surf(SUIT, z, 2 * math.pi * k / 36, g) for k in range(36)] for z, g in ((1.066, -.006), (1.068, .014), (1.112, .014), (1.114, -.006))], RUBBER, ["hips", "spine"], cap=False)
    fig.loops([[surf(SUIT, z, 2 * math.pi * k / 36, g) for k in range(36)] for z, g in ((1.082, .008), (1.083, .017), (1.097, .017), (1.098, .008))], BRASS, ["hips", "spine"], cap=False)
    # chest controls: an octagonal unit with a gold status face and three keys
    c = surf(SUIT, 1.335, FRONT, .010)
    M = Matrix.Translation(c) @ Matrix.Rotation(math.radians(4), 4, "X")
    fig.block(M @ Matrix.Translation((0, -.022, 0)), (.170, .056, .120), WEAVE, ["chest"], .014)
    fig.block(M @ Matrix.Translation((-.030, -.052, .014)), (.076, .008, .052), LIGHT, ["chest"], .003)
    for i in range(3):
        fig.ring(M @ Vector((.045, -.050, .036 - i * .030)), Vector((0, -1, 0)), [(.001, -.004), (.0115, -.004), (.0115, .007), (.009, .010), (.001, .010)], BRASS, ["chest"], 10, Vector((1, 0, 0)))
    fig.block(M @ Matrix.Translation((-.030, -.052, -.038)), (.076, .010, .014), BRASS, ["chest"], .003)
    for s in (-1, 1):                                    # air hoses to the pack
        cord(fig, [M @ Vector((s * .075, -.030, -.035)), Vector((s * .185, -.175, 1.245)), Vector((s * .252, -.060, 1.225)), Vector((s * .258, .070, 1.235)), Vector((s * .190, .200, 1.26))],
             .0135, RUBBER, ["chest"], 8)
    # belt: tether ring at the front, tool loops at the sides
    p = surf(SUIT, 1.09, FRONT + .42, .018)
    fig.ring(p + Vector((0, -.006, -.026)), Vector((.4, -1, 0)), [(.018, -.004), (.026, -.004), (.026, .004), (.018, .004)], BRASS, ["hips", "spine"], 20, Vector((0, 0, 1)))
    for a in (-1.15, -.80, 1.15):
        q = surf(SUIT, 1.05, FRONT + a, .020)
        n = (surf(SUIT, 1.05, FRONT + a, .10) - q).normalized()
        side = n.cross(Vector((0, 0, 1)))
        cord(fig, [q + Vector((0, 0, .03)), q + n * .030 + Vector((0, 0, .015)), q + n * .030 + Vector((0, 0, -.045)), q + Vector((0, 0, -.060))], .0055, BRASS, ["hips"], 6)
    # life-support and thruster pack
    B = ["chest"]
    P = Matrix.Translation((0, .262, 1.290))
    fig.block(P, (.400, .170, .520), WEAVE, B, .040)
    fig.block(P @ Matrix.Translation((0, .080, .02)), (.300, .040, .400), SHELL, B, .016)
    for s in (-1, 1):
        fig.tube(Vector((s * .080, .375, 1.10)), Vector((0, 0, 1)), [(0, .030, .030), (.02, .052, .052), (.35, .052, .052), (.375, .030, .030)], BRASS if s > 0 else SHELL, B, sides=16, per=1)
        for z in (1.17, 1.40):
            fig.ring(Vector((s * .080, .375, z)), Vector((0, 0, 1)), [(.050, -.008), (.057, -.008), (.057, .008), (.050, .008)], RUBBER, B, 16)
    fig.block(P @ Matrix.Translation((0, .098, .165)), (.10, .02, .030), LIGHT, B, .004)
    for i in range(5):                                   # ribbed radiator
        fig.block(P @ Matrix.Translation((0, .075, .222 + i * .014)), (.24, .060, .006), BRASS, B)
    jets = []
    for sx in (-1, 1):
        for up in (-1, 1):
            c = Vector((sx * .285, .275, 1.290 + up * .265))
            cord(fig, [Vector((sx * .17, .262, 1.290 + up * .19)), c], .020, RUBBER, B, 8)
            fig.block(Matrix.Translation(c), (.082, .082, .082), SHELL, B, .014)
            for d in ((sx, 0, 0), (0, 0, up), (0, 1, 0), (0, -1, 0)):
                d = Vector(d)
                fig.ring(c + d * .040, d, [(.010, 0), (.015, 0), (.022, .026), (.018, .026), (.010, .008)], BRASS, B, 12, Vector((0, 1, 0)) if not d.y else Vector((1, 0, 0)))
                jets.append((c + d * .066, d))
    for tag, sx in (("L", 1), ("R", -1)):
        d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        up, fore = f"upper_arm_{tag}", f"forearm_{tag}"
        fig.tube(o, d, [(-.075, .020, .020), (-.055, .060, .056), (-.01, .078, .074), (.05, .082, .076), (.15, .076, .072), (.22, .072, .070), (UPPER, .068, .068), (.37, .070, .066),
                        (.46, .064, .060), (.535, .058, .054)], WEAVE, [f"shoulder_{tag}", up, fore])
        for t, r in ((.075, .084), (.095, .083), (.115, .082)):      # shoulder and elbow bellows
            fig.ring(o + d * t, d, [(r - .012, -.007), (r + .004, -.004), (r + .004, .004), (r - .012, .007)], RUBBER, [up], 16, oval=.94)
        for t in (-.045, -.022, 0, .022, .045):
            fig.ring(o + d * (UPPER + t), d, [(.058, -.009), (.075, -.005), (.075, .005), (.058, .009)], RUBBER, [up, fore], 16, oval=.99)
        fig.ring(o + d * .165, d, [(.066, -.028), (.083, -.026), (.085, 0), (.083, .026), (.066, .028)], SHELL, [up], 24, oval=.95)
        fig.ring(o + d * .440, d, [(.056, -.045), (.071, -.043), (.069, .035), (.056, .038)], SHELL, [fore], 24, oval=.94)
        fig.ring(o + d * .545, d, [(.040, -.014), (.063, -.014), (.066, 0), (.063, .014), (.040, .014)], BRASS, [fore], 24)       # wrist seal
        if tag == "L":                                   # wrist controls on the outside of the left forearm
            n = Vector((d.z, 0, -d.x)) * -sx
            W = Matrix.Translation(o + d * .440 + n * .073) @ n.to_track_quat("Z", "X").to_matrix().to_4x4()
            fig.block(W, (.070, .062, .022), WEAVE, [fore], .006)
            fig.block(W @ Matrix.Translation((0, 0, .011)), (.052, .044, .006), LIGHT, [fore], .002)
        hand, fingers = [f"hand_{tag}"], [f"hand_{tag}", f"fingers_{tag}", f"fingertip_{tag}"]
        fig.tube(o, d, [(.545, .040, .034), (.580, .041, .029), (.615, .050, .027), (.655, .052, .024), (.677, .047, .018)], RUBBER, hand)
        fig.tube(o + d * .597 + Vector((-sx * d.z, 0, sx * d.x)) * -.021, d, [(0, .018, .004), (.01, .036, .008), (.055, .038, .008), (.065, .022, .004)], SHELL, hand, sides=16, per=1)
        for i, length in enumerate((.076, .086, .082, .066)):
            fan = (d + Vector((0, (i - 1.5) * .045, 0))).normalized()
            fig.tube(o + d * .664 + Vector((0, -.0375 + i * .025, 0)), fan, [(0, .0135, .0135), (length * .5, .0128, .0128), (length * .9, .0110, .0105), (length + .003, .005, .005)],
                     RUBBER, fingers, sides=12, per=4)
        fig.tube(o + d * .588 + Vector((0, -.030, 0)), (d + Vector((0, -.72, 0))).normalized(), [(0, .019, .019), (.032, .0170, .0162), (.062, .0142, .0135), (.076, .006, .006)],
                 RUBBER, hand, wide=Vector((0, 1, 0)).cross(d).normalized(), sides=12)
        thigh, shin = f"thigh_{tag}", f"shin_{tag}"
        x = sx * (HIP_X + .004)
        fig.stack([(.27, .064, .068, .010), (.33, .072, .077, .007), (.38, .083, .089, .005), (KNEE, .084, .090, -.002), (.65, .100, .106, 0), (.78, .112, .124, .002), (.88, .108, .128, .002), (.95, .080, .100, .002)],
                  WEAVE, [thigh, shin], x=x, sides=22)
        for z in (.455, .478, .500, .522, .545):         # knee bellows
            fig.ring(Vector((x, 0, z)), Vector((0, 0, 1)), [(.076, -.010), (.097, -.005), (.097, .005), (.076, .010)], RUBBER, [thigh, shin], 18)
        fig.tube(Vector((x, -.078, .50)), Vector((0, -1, 0)), [(0, .060, .060), (.018, .058, .064), (.030, .030, .034)], SHELL, [thigh, shin], wide=Vector((1, 0, 0)), sides=16, per=1)
        fig.ring(Vector((x, 0, .70)), Vector((0, 0, 1)), [(.100, -.05), (.121, -.045), (.129, .045), (.112, .05)], SHELL, [thigh], 28, oval=.915)
        foot = [shin, f"foot_{tag}"]
        F = [(.004, .062, .158, -.048, 2.8), (.030, .066, .164, -.048, 2.8), (.055, .065, .160, -.046, 2.7), (.085, .063, .140, -.034, 2.4), (.115, .064, .110, -.010, 2.2), (.16, .068, .084, .008, 2),
             (.24, .080, .086, .010, 2), (.33, .086, .092, .008, 2), (.345, .080, .086, .008, 2)]
        fig.stack(F, SHELL, foot, x=sx * (HIP_X + .006), sides=24, per=2)
        fig.stack([(0, .068, .166, -.048, 3), (.024, .070, .168, -.048, 3), (.028, .060, .150, -.048, 3)], RUBBER, [f"foot_{tag}"], x=sx * (HIP_X + .006), sides=32, per=1)       # magnetic sole
        for y in (-.150, .055):
            fig.block(Matrix.Translation((sx * (HIP_X + .006), y, .016)), (.146, .030, .012), LIGHT, [f"foot_{tag}"], .003)
        fig.ring(Vector((sx * (HIP_X + .006), .009, .335)), Vector((0, 0, 1)), [(.076, -.012), (.096, -.012), (.096, .012), (.076, .012)], BRASS, [shin], 28)
    return jets


def float_pose(u):
    """Weightless rest: knees and elbows half bent, everything drifting slowly."""
    s, c = math.sin(u), math.cos(u)
    return {"spine": [(X, 4 + 2 * s)], "chest": [(X, 4 - 2 * c)], "head": [(X, -6 + 2 * s), (Z, 5 * c)],
            "upper_arm_L": [(Y, -8 + 5 * s), (X, -24 + 4 * c)], "upper_arm_R": [(Y, 8 - 5 * c), (X, -24 - 4 * s)], "forearm_L": [(X, -40 + 5 * c)], "forearm_R": [(X, -40 + 5 * s)],
            "hand_L": [(Y, 6)], "hand_R": [(Y, -6)], "fingers_L": [(Y, 26)], "fingers_R": [(Y, -26)], "thigh_L": [(X, -26 + 5 * c), (Y, -5)], "thigh_R": [(X, -16 - 5 * c), (Y, 5)],
            "shin_L": [(X, 42 - 5 * s)], "shin_R": [(X, 34 + 5 * s)], "foot_L": [(X, 16)], "foot_R": [(X, 16)]}


def reach_pose(t, grip):
    """Right arm up and forward to a handhold; t blends in the reach, grip closes the hand."""
    p = float_pose(0)
    mix = lambda a, b: a + (b - a) * t
    p.update({"upper_arm_R": [(Y, mix(8, 6)), (X, mix(-24, -118))], "forearm_R": [(X, mix(-40, -16))], "fingers_R": [(Y, mix(-26, -12) - 80 * grip)],
              "head": [(X, mix(-6, -20)), (Z, mix(5, -8))], "chest": [(X, mix(2, -4)), (Z, 10 * t)], "upper_arm_L": [(Y, mix(-8, -26)), (X, -24)]})
    return p


def make(head=True):
    fig = Figure([material(*m) for m in PALETTE])
    helmet(fig)
    jets = suit(fig)
    arm, pieces = fig.build("OmbreySuit", "OmbreyRig")
    if head:
        pieces.append(add_head(arm))
    zero = (0, 0, 0)
    tau = 2 * math.pi
    clips = {"EVA_Float": clip(arm, "EVA_Float", [(1 + 15 * i, float_pose(tau * i / 8), (0, 0, .012 * math.sin(tau * i / 8))) for i in range(9)]),
             "EVA_Reach": clip(arm, "EVA_Reach", [(1, reach_pose(0, 0), zero), (22, reach_pose(1, 0), zero), (30, reach_pose(1, 1), zero), (52, reach_pose(1, 1), zero), (60, reach_pose(1, 0), zero), (82, reach_pose(0, 0), zero)])}
    # the sun shield moves alone, so it can close during any other clip
    pb = arm.pose.bones["visor"]
    set_pose(arm, {})
    arm.animation_data.action = bpy.data.actions.new("Visor_Close")
    rest = pb.bone.matrix_local.to_quaternion()
    for f, deg in ((1, 0), (24, STOW)):
        pb.rotation_quaternion = rest.inverted() @ Quaternion(X, math.radians(deg)) @ rest
        pb.keyframe_insert("rotation_quaternion", frame=f)
    clips["Visor_Close"] = add_track(arm, "Visor_Close")
    set_pose(arm, {})
    socks = [socket(f"Hand_{t}", arm, f"hand_{t}", matrix=hold_frame(t)) for t in "RL"]
    socks += [socket(f"RCS_{i + 1:02d}", arm, "chest", p, d) for i, (p, d) in enumerate(jets)]
    socks.append(socket("Tether", arm, "hips", surf(SUIT, 1.09, FRONT + .42, .03), (.4, -1, 0)))
    socks += [socket(f"Lamp_{t}", arm, "head", Vector((s * .163, -.13, 1.872)), (0, -1, 0)) for t, s in (("L", 1), ("R", -1))]
    # collision: an upright capsule-like hull round suit and pack
    bm = bmesh.new()
    for z, w, d in ((0, .20, .20), (.10, .30, .28), (1.75, .34, .32), (1.93, .24, .22), (1.98, .10, .10)):
        for k in range(12):
            a = 2 * math.pi * k / 12
            bm.verts.new((w * math.cos(a), .06 + (d + .06) * math.sin(a), z))
    bmesh.ops.convex_hull(bm, input=bm.verts)
    me = bpy.data.meshes.new("Collision_Suit")
    bm.to_mesh(me)
    bm.free()
    col = bpy.data.objects.new("Collision_Suit", me)
    bpy.context.collection.objects.link(col)
    col.parent, col.hide_render, col.display_type = arm, True, "WIRE"
    return arm, pieces, socks + [col], clips, jets


def rename_clip(path, old, new):
    """Renames one animation inside a .glb."""
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    data = json.loads(raw[20:20 + n])
    for a in data["animations"]:
        if a["name"] == old:
            a["name"] = new
    js = json.dumps(data, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    rest = raw[20 + n:]
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 20 + len(js) + len(rest)) + struct.pack("<I4s", len(js), b"JSON") + js + rest)
    return [a["name"] for a in data["animations"]]


def split_visor(path):
    """Visor_Close keeps only the visor's channels and every other clip gives them up, so both can play at once."""
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    data = json.loads(raw[20:20 + n])
    visor = next(i for i, d in enumerate(data["nodes"]) if d.get("name") == "visor")
    for a in data["animations"]:
        own = a["name"] == "Visor_Close"
        a["channels"] = [c for c in a["channels"] if (c["target"]["node"] == visor) == own]
        used = sorted({c["sampler"] for c in a["channels"]})
        a["samplers"] = [a["samplers"][i] for i in used]
        for c in a["channels"]:
            c["sampler"] = used.index(c["sampler"])
    js = json.dumps(data, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    rest = raw[20 + n:]
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 20 + len(js) + len(rest)) + struct.pack("<I4s", len(js), b"JSON") + js + rest)
    return {a["name"]: len(a["channels"]) for a in data["animations"]}


if __name__ == "__main__":
    ONLY = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else ("22_eva_front", "23_eva_back")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    arm, pieces, extra, clips, jets = make()
    out = os.path.join(HERE, "ombrey_eva.glb")
    export(out, [arm, *pieces, *extra], 121)
    write_tones(out)
    # the head against everything around it, for every mouth shape and expression
    from mathutils.bvhtree import BVHTree
    face, near = pieces[-1], []
    for ob in pieces[:-1]:
        for p in ob.data.polygons:
            if p.center.z > 1.57:
                near.append([ob.data.vertices[i].co for i in p.vertices])
    pts = [q for f in near for q in f]
    at, faces = 0, []
    for f in near:
        faces.append(range(at, at + len(f)))
        at += len(f)
    tree, gaps = BVHTree.FromPolygons(pts, faces), {}
    for k in face.data.shape_keys.key_blocks:
        gaps[k.name] = min((round(tree.find_nearest(v.co)[3] * 1000, 1), tuple(round(c, 3) for c in v.co)) for v in k.data if v.co.z > 1.59)
    low = min(gaps, key=lambda k: gaps[k][0])
    print("CHECK head to helmet, smallest gap mm:", low, gaps[low], "at rest", gaps["Basis"], "mouth open", gaps["viseme_aa"])
    com = Vector((0, .05, 1.10))
    res = authority([(p - com, d) for p, d in jets])
    print("BUILD OK triangles", tris(pieces), "height", round(max((o.matrix_world @ v.co).z for o in pieces for v in o.data.vertices), 3), "materials", len({m.name for o in pieces for m in o.data.materials}))
    print("CHECK thrusters", len(jets), "cannot do:", [k for k, v in res.items() if not v] or "nothing")
    cam = studio("--draft" in sys.argv)
    show(arm, clips["EVA_Float"], 1)
    arm.animation_data.action = None
    set_pose(arm, stand())
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "ombrey_eva.blend"))
    r = os.path.join(HERE, "renders")
    for name, loc, target, lens in (("22_eva_front", (.9, -4.4, 1.5), (0, .03, .985), 72), ("23_eva_back", (-1.9, 4.2, 1.6), (0, .08, .985), 70),
                                    ("draft_eva_helmet", (.55, -1.3, 1.85), (0, 0, 1.70), 60)):
        if name in ONLY:
            shoot(cam, os.path.join(r, name + ".png"), loc, target, lens, (900, 1200))
    for name, c, f in (("draft_eva_float", "EVA_Float", 31), ("draft_eva_reach", "EVA_Reach", 40), ("draft_eva_shield", "Visor_Close", 24)):
        if name in ONLY:
            set_pose(arm, {})
            show(arm, clips[c], f)
            shoot(cam, os.path.join(r, name + ".png"), (-1.6, -4.4, 1.5), (0, .03, 1.1), 56, (900, 1200))
    import movement
    movement.build(out, out, {"clips": {"Walk": {}}, "stride": .72, "cadence": .62, "bounce": .5, "arm_swing": .45, "toe_off": 14, "heel_strike": 6, "foot_lift": 1.5, "arm_out": 14, "stance_width": 1.25, "elbow": 24}, only=["Walk"])
    print("BUILD clips", rename_clip(out, "Walk", "EVA_Walk"), split_visor(out))
