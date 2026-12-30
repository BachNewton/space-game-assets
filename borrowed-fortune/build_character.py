"""Builds a Pellin crew member of the Loose Tide: rigged, 1.46 m tall, faded turquoise coveralls.

Run:  python run_blender.py build_character.py      (SHOTS=8,10 renders only those pictures, DRAFT=1 draws them small)

Writes pellin_crew.blend, pellin_crew.glb and renders/8 to 11. Clips: Idle, Greeting, Seated.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pellin_kit import *                         # noqa: E402,F403


def crew_mats(tone="brick"):
    return [material("Pellin skin", skin_of(tone), 0, .6), material("Coverall turquoise", (.085, .30, .29), 0, .8),
            material("Undershirt grey", (.34, .35, .33), 0, .85), material("Boots and belt", (.035, .032, .032), .1, .55),
            material("Coral patch", (.60, .175, .125), 0, .8), material("Mustard trim", (.58, .33, .055), .1, .6)]


def crew(name="PellinCrew", tone="brick", tweaks=None, clips=False):
    """Builds the dressed, unposed crew member and returns its rig."""
    SK, CLOTH, SHIRT, BOOT, PATCH, TRIM = range(6)
    s = Skin(crew_mats(tone))
    arm = rig(name)
    s.stack(TORSO, CLOTH, ["hips", "spine", "chest", "thigh_L", "thigh_R"], sides=44, per=4)
    s.loops([[on(TORSO, z, a, g) for a in turn(44)] for z, g in ((.838, -.003), (.840, .006), (.872, .006), (.874, -.003))], BOOT, ["hips", "spine"], cap=False)
    s.loops([[V((r * math.cos(a), .005 + r * 1.02 * math.sin(a), z + .010 * math.sin(a))) for a in turn(28)]       # open collar and shirt
             for z, r in ((1.074, .072), (1.108, .073), (1.140, .066), (1.141, .059), (1.112, .057))], CLOTH, ["chest", "neck"], cap=False)
    s.loops([[V((r * math.cos(a), .004 + r * 1.05 * math.sin(a), z + .006 * math.sin(a))) for a in turn(24)]
             for z, r in ((1.10, .0565), (1.150, .0555), (1.151, .0515), (1.12, .0505))], SHIRT, ["chest", "neck"], cap=False)
    front = math.radians(-90)
    s.loops([[on(TORSO, z, front + d, g) for d, g in ((-.045, -.002), (-.045, .003), (.045, .003), (.045, -.002))] for z in np.linspace(.88, 1.10, 10)],
            BOOT, ["spine", "chest"])                                # front closure
    s.loops([[on(TORSO, 1.030 + .017 * math.sin(b), math.radians(-58) + .017 * r / .12 * math.cos(b), g) for b in turn(20)]
             for r, g in ((1, -.002), (1, .003), (.55, .0032))], TRIM, ["chest"], cap=False)
    s.loops([[on(TORSO, 1.030 + .0085 * math.sin(b), math.radians(-58) + .0085 / .12 * math.cos(b), g) for b in turn(16)] for g in (-.002, .0045)], PATCH, ["chest"])
    for t, sx in (("L", 1), ("R", -1)):
        d, o = V((sx * ARM.x, 0, ARM.z)), V((sx * SHOULDER.x, 0, SHOULDER.z))
        limb = [f"upper_arm_{t}", f"forearm_{t}"]
        s.tube(o, d, [(-.060, .016, .014), (-.036, .034, .030), (0, .044, .041), (.05, .046, .043), (.13, .042, .039), (.22, .039, .037), (.285, .040, .038)],
               CLOTH, [f"shoulder_{t}", *limb], sides=22, per=3)
        s.tube(o, d, [(.262, .040, .038), (.264, .047, .045), (.284, .049, .047), (.302, .047, .045), (.304, .036, .034)], CLOTH, limb, sides=22, per=2)   # rolled cuff
        s.tube(o, d, [(.268, .0483, .0463), (.270, .0497, .0477), (.277, .0499, .0479), (.279, .0486, .0466)], TRIM, limb, sides=22, per=1, cap=False)
        s.tube(o, d, [(.24, .030, .029), (.30, .031, .029), (.36, .029, .027), (.44, .024, .021), (UPPER + FORE + .008, .022, .019)], SK, limb, sides=18)
        hand(s, t, sx, SK)
        leg = [f"thigh_{t}", f"shin_{t}"]
        s.stack([(.215, .040, .044, .008), (.30, .047, .051, .004), (.385, .050, .054, -.004), (.50, .057, .063, -.002), (.60, .063, .074, .002), (.67, .060, .080, .004), (.73, .046, .064, .004)],
                CLOTH, leg, x=sx * .080, sides=24)
        s.stack([(0, .043, .105, -.036), (.012, .046, .110, -.036), (.028, .046, .108, -.035), (.050, .044, .094, -.026), (.075, .041, .066, -.006), (.105, .042, .054, .008),
                 (.17, .046, .051, .010), (.225, .050, .054, .008), (.240, .050, .054, .008)], BOOT, [f"shin_{t}", f"foot_{t}"], x=sx * .084, sides=24, per=3)
    F = facing((.142, -.020, .555), (.93, -.36, .10))                # the one patched pocket
    s.part(lambda b: (cbox(b, F, (.082, .100, .016), CLOTH, .006), cbox(b, F @ T(0, .040, .006), (.088, .030, .014), CLOTH, .005),
                      cbox(b, F @ T(.008, -.016, .008) @ Matrix.Rotation(.12, 4, "Z"), (.050, .046, .006), PATCH, .002)), ["thigh_L"])
    s.build(name + "_Body", arm)
    new_head(arm, tone, tweaks, clips=clips)
    hands(arm)
    return arm


def wave(k, swing):
    return {**pair(upper_arm=[(Y, 4)], forearm=[(TWIST, -45), (Y, -112 + swing)], hand=[(TWIST, -45), (Y, swing * .5)], shoulder=[(Y, -5)], fingers=[(Y, -4)]),
            "head": [(Y, k * 4), (X, -3)], "chest": [(Y, k * 1.5)]}


SHRUG = {**pair(shoulder=[(Y, -13)], upper_arm=[(Y, 32)], forearm=[(TWIST, -50), (ELBOW, 78), (Z, 22)], hand=[(TWIST, -40), (Y, -14)], fingers=[(Y, 4)]),
         "head": [(Y, 11), (X, -4)], "chest": [(X, -3)]}


def main():
    scene = start(240)
    arm = crew(clips=True)
    body_clip(arm, "Idle", [(1, stand()), (50, stand(2.0, 7, .8)), (110, stand(.4, 7, 1.2)), (160, stand(2.0, -6, -.6)), (205, stand(.6, -6, -.8)), (241, stand())])
    body_clip(arm, "Greeting", [(1, stand()), (12, wave(0, 0)), (18, wave(1, 16)), (25, wave(-1, -14)), (32, wave(1, 16)), (39, wave(-1, -12)), (45, wave(0, 0)),
                                (58, SHRUG), (76, SHRUG), (92, stand())])
    body_clip(arm, "Seated", [(1, seated(), SIT), (40, seated(1.5, 4, 5, 8), SIT), (70, seated(.5, 1, 5, -4), SIT), (100, seated(2, 6, -7, 10), SIT), (130, seated(1, 2, -7), SIT),
                              (161, seated(), SIT)])
    pose(arm, {})
    export("pellin_crew", arm)
    write_tones("pellin_crew")
    express(arm, smile=.5)
    tally("pellin crew", arm)
    cam = studio(scene)
    shots = (("8_crew_front", stand(), (1.0, -3.7, 1.0), (0, 0, .735), 79), ("9_crew_back", stand(), (-1.3, 3.6, 1.1), (0, 0, .735), 79),
             ("10_crew_face", stand(0, 8), (.38, -1.25, 1.36), (0, 0, 1.285), 95), ("11_crew_greeting", None, (.7, -3.75, 1.0), (0, 0, .77), 76))
    pose(arm, stand())
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "pellin_crew.blend"))
    for name, turns, frm, at, lens in shots:
        if wanted(name):
            pose(arm, turns or wave(1, 14))
            look(cam, frm, at, lens)
            render(name)
    if wanted("shrug") and os.environ.get("SHOTS"):
        pose(arm, SHRUG)
        render("shrug")
        pose(arm, seated(), None, SIT)
        look(cam, (2.6, -2.4, 1.2), (0, -.1, .6), 90)
        render("sit")


if __name__ == "__main__":
    main()
