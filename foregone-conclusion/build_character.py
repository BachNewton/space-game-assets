"""Builds the Kesh as issued: 1.95 m, rigged, with a talking face, one file for each post.

Run:  python ..\\tools\\run_blender.py build_character.py [first second medic engineer]   optional: --only 8_crew_front (or none)

Writes kesh_crew.glb, or crew/kesh_<post>.glb for the posts named, each with the shared movement clips. Without a post it
also renders pictures 8 to 11. Every one has the same body, face and skin; the plates on the jaw count the years. Rank is the count on the chest: one bar for a
Kesh, two for the Second, three for the First, who also wears a lacquered yoke. A pale band marks the medic, a tool belt
and a dark band the engineer. The knotted cord on the belt is nobody's idea but theirs.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kesh import *  # noqa: E402,F403
from movement import build as move  # noqa: E402

AGE = dict(crew="served", medic="served", engineer="new", second="served", first="long_served")
BARS = dict(crew=1, medic=1, engineer=1, second=2, first=3)
HOW = dict(gesture="restrained", gesture_size=.85, energy=.75, sway=.8, bounce=.9, arm_swing=.85, toe_out=5, hem_fix=.9, seat_height=.50, console_height=1.05, fingers={"thumb_L": .4, "thumb_R": .4})


def uniform(b, C, post="crew"):
    trunk = ["hips", "spine", "chest"]
    legs(b, C["trousers"])
    boots(b, C["boots"])
    b.stack(TORSO, C["tunic"], trunk, sides=48, per=4)
    skirt(b, .872, C["tunic"], .020)
    b.band(TORSO, 1.052, 1.098, .0085, C["boots"], ["hips", "spine"], 48)                      # belt and plain buckle
    patch(b, TORSO, 1.056, 1.094, -99, -81, .0125, C["pale"], ["hips", "spine"], 2, 4)
    patch(b, TORSO, 1.100, 1.592, -92.2, -87.8, .0025, C["trousers"], trunk, 24, 2, sink=.003)            # closure
    collar(b, C["tunic"])
    sleeves(b, C["tunic"])
    for tag in S:
        cuff(b, tag, FORE - .062, FORE - .014, .0045, C["trousers"])
        hand(b, tag, C["skin"])
    for i in range(BARS[post]):                                                                 # the count
        patch(b, TORSO, 1.418 - i * .022, 1.431 - i * .022, -68, -50, .0045, C["count"], ["chest"], 1, 5)
    if post == "first":                                                                         # the yoke
        rows = [(z, rx + .010, ry + .011, y) for z, rx, ry, y in catmull(TORSO, 3) if 1.468 <= z <= 1.606]
        inner = [(z, rx - .014, ry - .015, y) for z, rx, ry, y in rows]
        b.skin([[Vector((p * math.cos(a), y + q * math.sin(a), z)) for a in (2 * math.pi * k / 40 for k in range(40))] for z, p, q, y in inner[:1] + rows + inner[-1:]], C["shell"], ["chest"], cap=False)
    if post == "medic":
        for tag in S:
            cuff(b, tag, .155, .215, .0045, C["pale"])
    if post == "engineer":
        for tag in S:
            cuff(b, tag, .155, .215, .0045, C["boots"])
    if post in ("medic", "engineer"):                                                           # what they carry for the others
        for a in ((-40, 220) if post == "engineer" else (220,)):
            p = surf(TORSO, 1.045, rad(a), .028)
            m = T(p) @ Matrix.Rotation(rad(a + 90), 4, "Z")
            b.block(m, (.088, .040, .092), C["pale" if post == "medic" else "boots"], ["hips"], .008)
            b.block(m @ T((0, -.004, .030)), (.094, .042, .036), C["trousers"], ["hips"], .006)
    a = rad(-28)                                                                                # the cord: a loop and one hanging end
    p, out = surf(TORSO, 1.074, a, .012), Vector((math.cos(a), math.sin(a), 0))
    side = Vector((-out.y, out.x, 0))
    cord(b, [p + side * .010 * math.sin(k * .7) + out * (.003 + .0022 * k) - Z * .013 * k for k in range(9)], C["cord"], ["hips"], knots=(0, 2, 4, 5, 7, 8))


def make(post="crew", name=None):
    C, mats = paints("skin", "tunic", "trousers", "boots", "count", "pale", "cord", *(["shell"] if post == "first" else []))
    b = Body()
    uniform(b, C, post)
    rig, body = b.build(name or "KeshCrew", mats)
    face = head(rig, AGE[post])
    batch_mark(rig, face, mats[C["boots"]])
    for tag in S:
        attach(rig, f"Hand_{tag}", f"hand_{tag}", palm(tag))
    return rig, body, face


def counted(k, open_):
    """Two fingers to the count on the chest, then the open hand held out: I am counted; so are you."""
    p = stand(1.0 * k)
    p["upper_arm_R"] = [(Y, -27 + 4 * k), (X, -22 * k + -6 * open_)]
    p["forearm_R"] = [("roll", 62 * k), (X, -14 - 100 * k + 46 * open_), (Z, (50 * k - 62 * open_))]
    p["hand_R"] = [("roll", 60 * open_)]
    p["fingers_R"] = [(Y, -16 + 12 * k)]
    p["head"] = [(X, 7 * k - 5 * open_)]
    return p


def clips(rig):
    low = (0, 0, -SEAT_DROP)
    return dict(idle=rig_clip(rig, "Idle", [(1, stand()), (31, stand(1.4, 3)), (61, stand()), (91, stand(1.4, -4)), (121, stand())]),
                greeting=rig_clip(rig, "Greeting", [(1, stand()), (20, counted(1, 0)), (32, counted(1, 0)), (50, counted(1, 1)), (70, counted(1, 1)), (96, stand())]),
                seated=rig_clip(rig, "Seated", [(1, seated(), low), (31, seated(1.2, 4), low), (61, seated(), low), (91, seated(1.2, -5), low), (121, seated(), low)]))


if __name__ == "__main__":
    ONLY, OUT = options(sys.argv)
    posts = [a for a in sys.argv[sys.argv.index("--") + 1:] if a in BARS] if "--" in sys.argv else []
    for post in posts or ["crew"]:
        scene = start()
        rig, body, face = make(post)
        C = clips(rig)
        file = "kesh_crew" if post == "crew" else os.path.join("crew", "kesh_" + post)
        os.makedirs(os.path.join(HERE, "crew"), exist_ok=True)
        export_rig(rig, file, 121)
        path = os.path.join(HERE, file + ".glb")
        move(path, path, HOW)
        n = 0
        for o in (body, face):
            o.data.calc_loop_triangles()
            n += len(o.data.loop_triangles)
        print("BUILD OK", file, "triangles", n, "materials", len(body.data.materials) + 1)
    if not posts and ONLY != ["none"]:
        show(rig, C["idle"], 1)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "kesh_crew.blend"))
        cam = studio()
        for name, clip_, f, loc, at, lens, size in (
                ("8_crew_front", "idle", 1, (1.25, -4.4, 1.35), (0, 0, .985), 72, (900, 1200)), ("9_crew_back", "idle", 1, (-1.75, 4.2, 1.45), (0, 0, .985), 72, (900, 1200)),
                ("10_crew_face", "idle", 1, (.42, -1.25, 1.86), (0, 0, 1.775), 82, (900, 1200)), ("11_crew_greeting", "greeting", 60, (.85, -4.5, 1.4), (0, 0, .985), 72, (900, 1200))):
            if not ONLY or name in ONLY:
                show(rig, C[clip_], f)
                view(cam, OUT, name, loc, at, lens, size)
