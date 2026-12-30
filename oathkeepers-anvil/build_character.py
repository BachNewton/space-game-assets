"""Builds a Brannoc crew member, original species of the Hearth-Oath Clans, rigged and animated.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_character.py
      optional, after `--`: --only 8_crew_front, --out DIR, --draft

Writes brannoc_crew.blend, brannoc_crew.glb and renders 8 to 11 beside this script. Clips: Idle (loop), Greeting, Seated (loop),
Mouth_Talk and Blink. Run tools/movement.py on the result afterwards for the shared movement clips.
Emblem and RankBar_1 to RankBar_4 are separate meshes: hide bars to lower the rank.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brannoc import *  # noqa: E402,F403
from heads import dressed, person, put_head, save_tones  # noqa: E402

ONLY, OUT = options(sys.argv)
scene = start()
TONE = "red"
CREW = [material("Skin", dressed("brannoc", TONE)["skin"], 0, .6), material("Black iron vest", (.034, .033, .035), 0, .8), material("Oxblood sleeves", (.120, .016, .014), 0, .8),
        material("Trousers", (.050, .046, .044), 0, .82), material("Boots", (.020, .017, .016), .1, .5), material("Hair", dressed("brannoc", TONE)["hair"], 0, .7),
        material("Brass", (.62, .37, .13), .9, .36)]
SKIN, VEST, SLEEVE, TROUSER, BOOT, HAIR, METAL = range(7)


def braid(fig, hair=None, tie=None):
    """One thick plait, gathered out of the hair at the nape and tied at the end."""
    hair, tie = HAIR if hair is None else hair, METAL if tie is None else tie
    path = smooth([list(p) for p in BRAID], 5)
    chain = ["head", "braid_1", "braid_2", "braid_3"]
    fig.blob((0, .104, 1.392), (.040, .030, .034), hair, ["head"], Matrix.Rotation(math.radians(35), 4, "X"), 14, 9)      # where the hair gathers
    n = 9
    for i in range(n * 2):                                                      # plaited strands, alternating sides
        p = Vector(path[min(int((i + .5) / (n * 2) * 28), 29)])
        t = (Vector(path[min(int((i + .5) / (n * 2) * 28) + 1, 30)]) - p).normalized()
        k = 1 - .35 * i / (n * 2)
        s = 1 if i % 2 else -1
        fig.blob(p + Vector((s * .0125 * k, .006, 0)), (.0235 * k, .0225 * k, .0330 * k), hair, chain,
                 t.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(-s * .55, 4, "Y"), 12, 7)
    e, t = BRAID[-1], (BRAID[-1] - BRAID[-2]).normalized()
    fig.tube(e - t * .012, t, [(0, .017, .017), (.002, .0205, .0205), (.026, .0205, .0205), (.028, .017, .017)], tie, ["braid_3"], sides=16, per=0)
    fig.tube(e + t * .012, t, [(0, .015, .015), (.022, .020, .020), (.048, .013, .013), (.060, .003, .003)], hair, ["braid_3"], sides=14)


def hands(fig, skin=None):
    skin = SKIN if skin is None else skin
    for tag, s in (("L", 1), ("R", -1)):
        d, o = Vector((s * ARM_DIR.x, 0, ARM_DIR.z)), Vector((s * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        w0 = UPPER + FORE
        hand, fingers = [f"hand_{tag}"], [f"hand_{tag}", f"fingers_{tag}"]
        fig.tube(o, d, [(w0 - .035, .040, .034), (w0 + .010, .042, .030), (w0 + .045, .053, .028), (w0 + .085, .056, .025), (w0 + .108, .050, .018)], skin, hand)
        for i, length in enumerate((.074, .084, .080, .064)):
            fan = (d + Vector((0, (i - 1.5) * .05, 0))).normalized()
            fig.tube(o + d * (w0 + .094) + Vector((0, -.040 + i * .0268, 0)), fan,
                     [(0, .0130, .0135), (length * .5, .0122, .0125), (length * .88, .0106, .0106), (length, .0045, .0045)], skin, fingers, sides=10, per=2)
        fig.tube(o + d * (w0 + .020) + Vector((0, -.032, 0)), (d + Vector((0, -.80, 0))).normalized(),
                 [(0, .0185, .0185), (.034, .0165, .0160), (.064, .0135, .0130), (.076, .006, .006)], skin, hand, wide=Vector((0, 1, 0)).cross(d).normalized(), sides=12)


def dress(fig):
    """The crew uniform. The head is fitted afterwards, once the skeleton exists."""
    # padded vest: quilted in broad channels, cut square at the hip, over a plain oxblood shirt
    rows = []
    n = 56
    for i in range(n + 1):
        z = .635 + (1.262 - .635) * i / n
        _, rx, ry, yc = section(TORSO, z)
        q = abs(math.sin(math.pi * (z - .635) / .0784))
        g = (.012 + .012 * q ** .55) * min(1, (1.268 - z) / .03 + .25)
        rows.append((z, rx + g, ry + g, yc))
    rows = [(.637, rows[0][1] - .03, rows[0][2] - .03, .004)] + rows
    fig.stack(rows, VEST, ["hips", "spine", "chest", "thigh_L", "thigh_R"], sides=40, per=0)
    for (za, zb, u0, u1) in ((.645, 1.24, -.024, .024),):                   # front flap with three toggles
        lp = []
        for i in range(23):
            z = za + (zb - za) * i / 22
            lp.append([surf(TORSO, z, math.radians(-90) + u / .17, g) for u, g in ((u0, .010), (u0 + .004, .030), (u1 - .004, .030), (u1, .010))])
        fig.loops(lp, VEST, ["hips", "spine", "chest"])
    for z in (.86, .98, 1.10):
        p = surf(TORSO, z, math.radians(-90), .031)
        fig.tube(p - Vector((.030, 0, 0)), Vector((1, 0, 0)), [(0, .004, .004), (.004, .0085, .0085), (.056, .0085, .0085), (.060, .004, .004)], METAL,
                 ["spine", "chest"], sides=10, per=0)
    fig.stack([(1.240, .120, .110, .010), (1.270, .098, .098, .014), (1.292, .090, .091, .017), (1.299, .086, .087, .017), (1.294, .080, .081, .017), (1.265, .076, .077, .017)],
              SLEEVE, ["chest", "neck"], sides=32, per=2, cap=False)         # shirt collar
    for w0, w1, z0, z1 in ((-.021, .021, -.020, -.014), (-.021, -.015, -.016, .016), (.015, .021, -.016, .016), (-.004, .004, -.006, .022)):
        lp = [[surf(TORSO, 1.135 + z, math.radians(-57) + w / .20, g) for w, g in ((w0, .015), (w0, .0265), (w1, .0265), (w1, .015))] for z in (z0, z1)]
        fig.loops(lp, METAL, ["chest"], part="Emblem", flat=True)            # an open hearth with one flame
    braid(fig)
    hands(fig)
    for tag, s in (("L", 1), ("R", -1)):
        d, o = Vector((s * ARM_DIR.x, 0, ARM_DIR.z)), Vector((s * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        w0 = UPPER + FORE
        fig.tube(o, d, [(-.070, .030, .028), (-.045, .062, .056), (0, .083, .074), (.06, .080, .072), (.15, .069, .064), (UPPER - .01, .064, .061), (UPPER + .05, .070, .066),
                        (UPPER + .11, .067, .062), (w0 - .045, .056, .051), (w0 - .030, .057, .052), (w0 - .012, .054, .049)], SLEEVE,
                 [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"], sides=24)
        fig.tube(o, d, [(w0 - .034, .052, .047), (w0 - .032, .0600, .0550), (w0 - .008, .0585, .0535), (w0 - .006, .050, .045)], VEST, [f"forearm_{tag}"], sides=24, per=0)
        out = d.cross(Vector((0, 1, 0))).normalized()
        out = -out if out.z < 0 else out
        for i in range(4):                                                      # rank bars above the cuff
            t0, lp = w0 - .050 - i * .0165, []
            for k in range(9):
                a = math.radians(-28 + 56 * k / 8)
                r1, r2 = [v for v in section([(q, x, y, 0) for q, x, y in ((UPPER + .05, .070, .066), (UPPER + .11, .067, .062), (w0 - .045, .056, .051), (w0 - .030, .057, .052))], t0)][1:3]
                lp.append([o + d * (t0 + t) + Vector((0, 1, 0)) * ((r1 + g) * math.sin(a)) + out * ((r2 + g) * math.cos(a)) for t, g in ((-.004, -.004), (-.004, .003), (.004, .003), (.004, -.004))])
            fig.loops(lp, METAL, [f"forearm_{tag}"], part=f"RankBar_{i + 1}")
        fig.stack([(.24, .066, .072, .010), (.34, .076, .080, .004), (.42, .078, .082, -.004), (.54, .092, .098, 0), (.68, .102, .112, .002), (.78, .085, .105, .002)],
                  TROUSER, [f"thigh_{tag}", f"shin_{tag}"], x=s * .122, sides=26)
        fig.stack([(0, .060, .138, -.046), (.014, .064, .144, -.046), (.034, .064, .142, -.045), (.062, .061, .124, -.034), (.090, .058, .094, -.010), (.120, .060, .076, .010),
                   (.180, .068, .076, .013), (.255, .079, .084, .010), (.330, .085, .089, .004), (.350, .086, .090, .004)], BOOT, [f"shin_{tag}", f"foot_{tag}"], x=s * .130, sides=30)


def grip_empties(rig, size=1.0):
    """Hand_R and Hand_L sit in the middle of the closed palm: -Y points out past the thumb, +Z back along the forearm.

    Put a tool in a hand by lining up its Grip_Main (or Grip_Off) empty with the hand's empty.
    """
    for tag, s in (("L", 1), ("R", -1)):
        d = Vector((s * ARM_DIR.x, 0, ARM_DIR.z))
        inward = d.cross(Vector((0, 1, 0))) * (1 if s > 0 else -1)
        ob = bone_empty(rig, f"Hand_{tag}", f"hand_{tag}", (Vector((s * SHOULDER.x, SHOULDER.y, SHOULDER.z)) + d * (UPPER + FORE + .078) + inward * .040) * size)
        ob.matrix_world = frame(ob.matrix_world.translation, -d, Y)


def crew_clips(rig):
    curl = both(fingers=(-.10, -.34, -.92))
    calm = lambda b, look=0.0: ({**STAND, **curl}, {"chest": [(X, b * .8)], "head": [(X, -b * .6), (Z, look)], "braid_1": [(X, b)], "braid_2": [(X, b * 1.4)]}, (0, 0, 0))
    idle = clip(rig, "Idle", [(1, *calm(0)), (31, *calm(1.6, 4)), (61, *calm(0)), (91, *calm(1.6, -5)), (121, *calm(0))])
    # greeting: forearms knocked together once in front of the chest, then opened
    guard = {**STAND, **both(upper_arm=(.10, -.70, -.70), forearm=(-.14, -.62, .77), hand=(-.10, -.50, .86), fingers=(-.45, -.60, -.30))}
    knock = {**STAND, **both(upper_arm=(-.20, -.76, -.62), forearm=(-.62, -.42, .66), hand=(-.34, -.42, .84), fingers=(-.45, -.60, -.30))}
    open_ = {**STAND, **both(upper_arm=(.42, -.46, -.78), forearm=(.55, -.68, .48), hand=(.55, -.70, .46), fingers=(.50, -.78, .36))}
    nod = lambda a: {"head": [(X, a)], "chest": [(X, a * .4)], "braid_1": [(X, -a * .6)]}
    greet = clip(rig, "Greeting", [(1, *calm(0)), (16, guard, nod(-2), (0, 0, 0)), (22, knock, nod(6), (0, 0, 0)), (28, knock, nod(6), (0, 0, 0)),
                                   (44, open_, nod(3), (0, 0, 0)), (60, open_, nod(3), (0, 0, 0)), (81, *calm(0))])
    sat = lambda b, look=0.0: (SIT, {"chest": [(X, b * .7)], "head": [(X, -b * .5), (Z, look)], "braid_1": [(X, b)]}, SIT_DROP)
    seated = clip(rig, "Seated", [(1, *sat(0)), (31, *sat(1.4, 5)), (61, *sat(0)), (91, *sat(1.4, -6)), (121, *sat(0))])
    return idle, greet, seated


def crew():
    fig = Figure(CREW)
    dress(fig)
    rig, pieces = fig.build("BrannocCrew")
    pieces.append(put_head(rig, person(TONE), "BrannocCrew_Head"))
    grip_empties(rig)
    return rig, pieces, crew_clips(rig)


if __name__ == "__main__":
    rig, pieces, (idle, greet, seated) = crew()
    scene.frame_start, scene.frame_end = 1, 121
    export_rig(rig, "brannoc_crew.glb")
    save_tones("brannoc_crew.glb")
    studio()
    cam = camera_and_look()
    play(rig, idle, 1)
    aim(cam, (1.1, -3.7, 1.15), (0, 0, .78))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "brannoc_crew.blend"), compress=True)
    # knock check: closest approach of the forearm bones, against the sleeve radius
    play(rig, greet, 25)
    p = {t: rig.pose.bones[f"forearm_{t}"] for t in "LR"}
    gap = min((p["L"].head.lerp(p["L"].tail, a / 10) - p["R"].head.lerp(p["R"].tail, a / 10)).length for a in range(11))
    print("GREETING CHECK forearm centres", round(gap, 3), "m apart; sleeves are about .11 across")
    for name, loc, target, lens, c, f in (("8_crew_front", (.82, -3.12, 1.05), (0, 0, .78), 62, idle, 1), ("9_crew_back", (-1.12, 3.0, 1.15), (0, 0, .78), 62, idle, 1),
                                          ("10_crew_face", (.34, -1.35, 1.44), (0, 0, 1.37), 70, idle, 1), ("11_crew_greeting", (.50, -3.2, 1.05), (0, 0, .78), 62, greet, 25),
                                          ("x_open", (.7, -4.0, 1.2), (0, 0, .80), 43, greet, 50), ("x_sit", (2.6, -3.0, 1.0), (0, 0, .60), 43, seated, 1)):
        if name not in ONLY if ONLY else name.startswith("x_"):
            continue
        play(rig, c, f)
        cam.data.lens = lens
        aim(cam, loc, target)
        shoot(OUT, name, (900, 1200) if "face" not in name else (1200, 1200))
    n = 0
    for ob in pieces:
        ob.data.calc_loop_triangles()
        n += len(ob.data.loop_triangles)
    print("BUILD OK triangles", n, "height", round(max(v.co.z for v in pieces[0].data.vertices), 3), "parts", [o.name for o in pieces])
