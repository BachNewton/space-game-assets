"""Builds the Marowen crew member: about 1.75 m, rigged, with Idle, Greeting and Seated clips.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_character.py [-- options, see kit.py]

Writes marowen_crew.blend, marowen_crew.glb and renders 8 to 11. The body and skeleton live in marowen.py.
Seated keeps the origin on the floor, for a seat 0.42 m high.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from marowen import *  # noqa: F403
from marowen_faces import express, give_head, write_tones

CREW = []


def crew_materials():
    """The five body materials, made once per scene so other scripts can borrow the crew."""
    if not CREW:
        CREW.extend([
            material("Skin", (.55, .22, .08), .0, .60), material("Work jacket", (.78, .70, .56), .0, .80), material("Trousers", (.125, .085, .055), .0, .80),
            material("Boots", (.045, .032, .025), .0, .60), material("Marigold trim", (.78, .32, .03), .0, .75)])
    return CREW


SKIN, COAT, TROUSER, BOOT, TRIM = range(5)


def strip(b, path, half, mat, bones, lift=.0035):
    """Flat trim laid on the jacket. path: (degrees round the body, height)."""
    loops = []
    for i, (a, z) in enumerate(path):
        (a0, z0), (a1, z1) = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        t = Vector(((a1 - a0) * .0035, z1 - z0)).normalized()
        n = Vector((-t.y, t.x)) * half
        loops.append([surf(TORSO, z + n.y * k, rad(a + n.x * k / .0035), g) for k, g in ((-1, -.003), (-1, lift), (1, lift), (1, -.003))])
    b.skin(loops, mat, bones)


def dress(b):
    trunk = ["hips", "spine", "chest", "thigh_L", "thigh_R"]
    b.stack(TORSO, COAT, trunk, sides=48, per=5)
    b.band(TORSO, .757, .785, .0035, TRIM, trunk, 48)                # marigold hem
    b.band(TORSO, 1.028, 1.066, .0045, BOOT, ["hips", "spine"], 48)  # plain belt
    strip(b, [(-90, z) for z in (1.066, 1.12, 1.18, 1.24, 1.30, 1.35, 1.385)], .013, TRIM, trunk[:3])
    for i, (r, up) in enumerate(((1.7, .0), (1.2, .0145), (.72, .029))):   # emblem: three hulls sharing one horizon
        strip(b, [(-60 + 7.6 * r * k / 5, 1.245 + up + .009 * r * (1 - (k / 5) ** 2)) for k in range(-5, 6)], .0032, TRIM, ["chest"], .003)
    loops = []                                                       # soft standing collar
    for h, g in ((0, .002), (.5, .006), (1, .009), (1.06, .004), (1, -.002), (.4, -.004)):
        loops.append([Vector(((.0625 + g) * math.cos(a), .0175 + (.0625 + g) * math.sin(a), 1.404 + h * (.044 + .012 * math.sin(a))))
                      for a in [2 * math.pi * k / 40 for k in range(40)]])
    b.skin(loops, COAT, ["chest", "neck"], cap=False)
    for tag, sx in (("L", 1), ("R", -1)):
        o, d = Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z)), Vector((sx * ARM_DIR.x, 0, ARM_DIR.z))
        arm = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
        b.tube(o, d, [(-.060, .026, .024), (-.034, .052, .046), (0, .063, .059), (.05, .065, .060), (.14, .061, .057), (.23, .057, .054),
                      (.275, .055, .053), (.33, .055, .052), (.43, .048, .046), (.518, .044, .041)], COAT, arm)
        b.tube(o, d, [(.490, .040, .037), (.492, .0495, .0465), (.516, .0480, .0450), (.518, .036, .033)], TRIM, [f"forearm_{tag}"], per=1)
        hand(b, tag, SKIN)
        x = sx * .114
        b.stack([(.26, .056, .060, .010), (.38, .064, .070, .005), (.485, .067, .072, -.001), (.63, .080, .087, 0), (.77, .090, .100, .002),
                 (.92, .072, .095, .002)], TROUSER, [f"thigh_{tag}", f"shin_{tag}"], x=x, sides=24)
        b.stack([(0, .053, .130, -.044), (.014, .056, .135, -.044), (.034, .056, .134, -.043), (.062, .053, .117, -.033), (.088, .050, .088, -.011),
                 (.118, .052, .068, .008), (.18, .056, .063, .012), (.27, .067, .073, .009), (.330, .071, .077, .006), (.350, .070, .076, .006)],
                BOOT, [f"shin_{tag}", f"foot_{tag}"], x=sx * .120, sides=28)


def greet(open_):
    """Both palms open outward at waist height; open_ runs from 0 to 1."""
    p = stand(1.2 * open_)
    for tag, s in (("L", 1), ("R", -1)):
        p[f"upper_arm_{tag}"] = [(Y, s * (27 - 3 * open_)), (X, 6 * open_)]
        p[f"forearm_{tag}"] = [("roll", -s * 60 * open_), (X, -14 - 70 * open_), (Z, s * 26 * open_)]
        p[f"hand_{tag}"] = [("roll", -s * 48 * open_), (X, 10 * open_)]
        p[f"fingers_{tag}"] = [(Y, s * (16 - 14 * open_))]
    p["head"] = [(X, 7 * math.sin(math.pi * min(open_, 1) / 2))]
    p["chest"] = [(X, 2 * open_)]
    return p


def make(name="MarowenCrew", tone="amber", face=None, talk=False):
    b = Body()
    dress(b)
    rig, body = b.build(name, crew_materials())
    give_head(rig, body, tone, face, talk)
    for tag in "LR":
        attach(rig, f"Hand_{tag}", f"hand_{tag}", palm(tag))
    low = (0, 0, -SEAT_DROP)
    clips = dict(
        idle=rig_clip(rig, "Idle", [(1, stand()), (31, stand(1.6, 3)), (61, stand()), (91, stand(1.6, -4)), (121, stand())]),
        greeting=rig_clip(rig, "Greeting", [(1, stand()), (22, greet(1)), (34, greet(.93)), (46, greet(1)), (56, greet(1)), (80, stand())]),
        seated=rig_clip(rig, "Seated", [(1, seated(), low), (31, seated(1.4, 4), low), (61, seated(0, 0, 2), low), (91, seated(1.4, -5), low), (121, seated(), low)]))
    return rig, body, clips


if __name__ == "__main__":
    reset()
    rig, body, clips = make(talk=True)
    export_rig(rig, "marowen_crew", 121)
    write_tones("marowen_crew")
    parts = [o for o in rig.children_recursive if o.type == "MESH"]
    print("BUILD OK marowen_crew triangles:", sum(len(p.vertices) - 2 for o in parts for p in o.data.polygons), "height: %.3f" % max((o.matrix_world @ v.co).z for o in parts for v in o.data.vertices))
    st = lounge()
    show(rig, clips["idle"], 1)
    portrait(st, "8_crew_front", (1.2, -4.0, 1.25), (0, 0, .875), 70, (900, 1200))
    portrait(st, "9_crew_back", (-1.65, 3.9, 1.35), (0, 0, .875), 70, (900, 1200))
    portrait(st, "10_crew_face", (.38, -1.15, 1.63), (0, 0, 1.55), 66, (1000, 1000))
    show(rig, clips["greeting"], 46)
    express(rig, smile=.8, brows_up=.3)
    portrait(st, "11_crew_greeting", (.7, -4.1, 1.3), (0, 0, .875), 70, (900, 1200))
    express(rig)
    if "close" in OPT:
        show(rig, clips["seated"], 1)
        portrait(st, "c9_seated", (3.2, -3.2, 1.2), (0, 0, .7), 60, (900, 1200))
        show(rig, clips["greeting"], 46)
        portrait(st, "c10_hand", (.9, -1.5, 1.35), (.35, -.25, 1.05), 70, (1000, 1000))
    show(rig, clips["idle"], 1)
    save("marowen_crew")
