"""Builds an Ombrey crew member of the Ledger Houses, 1.9 m tall, rigged and animated.

Run through the fleet queue:  run_blender.py build_character.py [--draft] [--only 8_crew_front,...] [--no-render]
Writes ombrey_crew.blend, ombrey_crew.glb and renders 8 to 11.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ombrey import *  # noqa: E402,F403

PALETTE = [("Ombrey skin", (.105, .036, .046), 0, .6), ("House jacket", (.072, .006, .016), 0, .8), ("Trousers", (.045, .034, .036), 0, .8),
           ("Boots", (.022, .015, .014), .1, .5), ("Brass", (.76, .47, .17), 1, .3)]
SKIN, COAT, TROUSER, BOOT, BRASS = range(5)
# Several crew in one scene are different people. The first is the one in ombrey_crew.glb.
PEOPLE = [("mid", {}), ("light", {"hair": {"bun": .026}, "brows": {"thick": .8}, "nose": {"size": .017}}), ("dark", {"width": .069, "hair": {"thick": .014, "front": 47}, "brows": {"thick": 1.5}}),
          ("mid", {"width": .063, "hair": {"thick": .007, "front": 55, "temple": 52}, "mouth": {"wide": 10.3}}), ("light", {"jaw": .97, "hair": {"lumps": .8, "lump_size": 24, "thick": .012}})]
made = 0

# The jacket: narrow shoulders, weight low, a long clean line to the hem
JACKET = [(.700, .246, .196, .004, 2.3), (.74, .250, .200, .004, 2.3), (.84, .256, .206, .002, 2.35), (.95, .254, .208, -.002, 2.4), (1.06, .240, .198, -.006, 2.4),
          (1.17, .218, .174, -.006, 2.4), (1.28, .200, .148, -.004, 2.4), (1.37, .196, .131, -.001, 2.4), (1.43, .199, .118, .004, 2.3),
          (1.482, .174, .098, .010, 2.2), (1.515, .100, .074, .014, 2.1), (1.535, .056, .056, .015, 2)]


def body(fig):
    fig.stack(JACKET, COAT, SKIRT, sides=48, per=4)
    ang = lambda x: -math.pi / 2 + x                 # 0 is the middle of the front
    # overlapped front edge, running from collar to hem slightly to one side
    zs = [.703 + (1.50 - .703) * i / 26 for i in range(27)]
    def edge(z):
        return .10 + .22 * max(1 - abs(z - 1.10) / .55, 0) * .5
    fig.loops([[surf(JACKET, z, ang(edge(z) + a), g) for a, g in ((-.30, -.003), (-.22, .004), (.0, .007), (.03, .0055), (.035, -.003))] for z in zs], COAT, SKIRT)
    # welt at the hem
    fig.loops([[surf(JACKET, z, 2 * math.pi * k / 48, g) for k in range(48)] for z, g in ((.704, -.004), (.702, .006), (.728, .007), (.733, -.002))], COAT, SKIRT, cap=False)
    # the single brass closure: an octagon on the front edge at the waist
    c = surf(JACKET, 1.10, ang(edge(1.10) - .02), .006)
    n = (surf(JACKET, 1.10, ang(edge(1.10) - .02), .05) - c).normalized()
    for r, t0, t1 in ((.024, -.004, .006), (.017, .004, .0095)):
        fig.ring(c, n, [(.0005, t0), (r, t0), (r, t1 - .002), (r - .002, t1), (.0005, t1)], BRASS, ["hips", "spine"], sides=8, wide=Vector((1, 0, 0)))
    # standing collar
    loops = []
    for h, g in ((0, .004), (.5, .006), (.93, .008), (1, .005), (1, -.001), (.4, -.003)):
        loops.append([Vector(((.0535 + g) * math.cos(a), .015 + (.0545 + g) * math.sin(a), 1.512 + (.052 + .010 * math.sin(a)) * h))
                      for a in (math.radians(10 * k) for k in range(36))])
    fig.loops(loops, COAT, ["chest", "neck"], cap=False)

    for tag, sx in (("L", 1), ("R", -1)):
        d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        fig.tube(o, d, [(-.060, .014, .012), (-.045, .034, .028), (-.01, .054, .046), (.05, .060, .053), (.15, .056, .052), (.25, .052, .050),
                        (UPPER, .050, .049), (.37, .051, .047), (.48, .045, .041), (.553, .043, .037)], COAT, [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"])
        fig.tube(o, d, [(.522, .040, .034), (.524, .0455, .0395), (.556, .0455, .0395), (.558, .036, .030)], COAT, [f"forearm_{tag}"], per=1)       # turned cuff
        bare_hand(fig, tag, SKIN)
        leg = [f"thigh_{tag}", f"shin_{tag}"]
        fig.stack([(.26, .056, .060, .010), (.40, .062, .067, .004), (KNEE, .066, .071, -.002), (.65, .080, .086, 0), (.80, .094, .104, .002), (.95, .080, .100, .002)],
                  TROUSER, leg, x=sx * (HIP_X + .003), sides=24)
        foot = [f"shin_{tag}", f"foot_{tag}"]
        fig.stack([(0, .049, .136, -.050, 2.4), (.014, .052, .141, -.050, 2.4), (.034, .052, .140, -.049, 2.4), (.060, .050, .122, -.038, 2.2), (.086, .048, .090, -.013, 2),
                   (.116, .049, .066, .008, 2), (.17, .053, .060, .012, 2), (.27, .063, .068, .009, 2), (.31, .066, .071, .006, 2), (.325, .066, .071, .006, 2)],
                  BOOT, foot, x=sx * (HIP_X + .006), sides=28)


def greeting(turn, lift):
    """Right hand offered palm up, then turned over, as if closing an agreement."""
    p = stand(1)
    p.update({"upper_arm_R": [(Y, -20), (X, -34 * lift), (Z, 6 * lift)], "forearm_R": [(X, -14 - 46 * lift), (Y, -6 * (1 - lift))],
              "hand_R": [(ROLL_R, (85 - 170 * turn) * lift)], "fingers_R": [(Y, -12 * (1 - lift))], "head": [(X, 6 * lift * turn), (Z, 4 * lift)], "spine": [(X, 3 * lift * turn)]})
    return p


def make(who=None):
    """Body, head, rig, clips and hand sockets. Returns armature, meshes, sockets and clips."""
    global made
    tone, look = PEOPLE[(made if who is None else who) % len(PEOPLE)]
    made += 1
    fig = Figure([material(*m) for m in PALETTE])
    body(fig)
    arm, pieces = fig.build("Ombrey", "OmbreyRig")
    pieces.append(add_head(arm, tone, look, skin=next(m for m in pieces[0].data.materials if m.name.startswith("Ombrey skin"))))
    zero = (0, 0, 0)
    clips = {"Idle": clip(arm, "Idle", [(1, stand(), zero), (31, stand(1.6, 3), zero), (61, stand(), zero), (91, stand(1.6, -4), zero), (121, stand(), zero)]),
             "Greeting": clip(arm, "Greeting", [(1, stand(), zero), (18, greeting(0, 1), zero), (36, greeting(0, 1), zero), (52, greeting(1, 1), zero), (68, greeting(1, 1), zero), (90, stand(), zero)]),
             "Seated": clip(arm, "Seated", [(1, seated(), SEAT_DROP), (31, seated(1, 5, 6), SEAT_DROP), (61, seated(0, 0, 0), SEAT_DROP), (91, seated(1, -5, -6), SEAT_DROP), (121, seated(), SEAT_DROP)])}
    set_pose(arm, {})                                # sockets are placed on the rest pose
    socks = [socket(f"Hand_{t}", arm, f"hand_{t}", matrix=hold_frame(t)) for t in "RL"]
    return arm, pieces, socks, clips


# unhurried and upright: short measured steps, little bounce, small exact gestures
MOVES = {"stride": .90, "cadence": .88, "bounce": .75, "sway": 1.15, "stoop": -2, "arm_swing": .75, "run_stride": .9, "gesture": "precise", "gesture_size": .9,
         "energy": .85, "fingers": {"fingertip_L": .7, "fingertip_R": .7}, "hem_fix": .9, "seat_height": .50, "clips": {"Talk": {"arm_out": 27}, "Console": {"console_height": 1.08}}, "toe_out": 9, "stance_width": 1.1}

if __name__ == "__main__":
    ONLY = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    arm, pieces, socks, clips = make()
    export(os.path.join(HERE, "ombrey_crew.glb"), [arm, *pieces, *socks], 121)
    write_tones(os.path.join(HERE, "ombrey_crew.glb"))
    print("BUILD OK triangles", tris(pieces), "height", round(max((o.matrix_world @ v.co).z for o in pieces for v in o.data.vertices), 3))
    cam = studio("--draft" in sys.argv)
    show(arm, clips["Idle"], 1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "ombrey_crew.blend"))
    sys.path.insert(0, os.path.join(HERE, "..", "tools"))
    import movement
    movement.build(os.path.join(HERE, "ombrey_crew.glb"), os.path.join(HERE, "ombrey_crew.glb"), MOVES)
    if "--no-render" not in sys.argv:
        for name, loc, target, lens, act, f, size in (
                ("8_crew_front", (.75, -4.4, 1.5), (0, 0, .96), 72, "Idle", 1, (900, 1200)), ("9_crew_back", (-1.8, 4.2, 1.55), (0, 0, .96), 74, "Idle", 1, (900, 1200)),
                ("10_crew_face", (.42, -1.2, 1.74), (0, 0, 1.68), 70, "Idle", 1, (1000, 1000)), ("11_crew_greeting", (-1.3, -4.4, 1.45), (0, -.1, .96), 73, "Greeting", 27, (900, 1200)),
                ("draft_turned", (-1.3, -4.4, 1.45), (0, -.1, .96), 73, "Greeting", 60, (900, 1200)), ("draft_seated", (2.6, -3.6, 1.4), (0, -.2, .75), 62, "Seated", 1, (900, 1200))):
            if ONLY and name not in ONLY or not ONLY and name.startswith("draft"):
                continue
            show(arm, clips[act], f)
            shoot(cam, os.path.join(HERE, "renders", name + ".png"), loc, target, lens, size)
