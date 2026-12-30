"""Builds three Kesh who don't fight: a nursery minder, a maker and an old one past their fifteen years.

Run:  python ..\\tools\\run_blender.py build_civilians.py resident|townsperson|elder      builds that file
      python ..\\tools\\run_blender.py build_civilians.py pictures                         renders 60, and render_people.py makes 61   (--only, --out DIR, --draft)

Writes civilians/kesh_resident.glb, kesh_townsperson.glb and kesh_elder.glb with the shared movement clips. They have the
crew's body, skeleton, face and skin, because every Kesh is made to one pattern. Their clothes are the first thing any of
them has chosen.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_character import *  # noqa: E402,F403

TRUNK = ["hips", "spine", "chest"]
HANG = ["hips", "thigh_L", "thigh_R"]


def neckline(b, mat, rows, grow=0.0):
    """Soft open collar. rows: height and radius."""
    b.skin([[Vector(((r + grow) * math.cos(a), .007 + (r + grow) * math.sin(a), z + .012 * math.sin(a))) for a in (2 * math.pi * k / 36 for k in range(36))] for z, r in rows], mat, ["chest", "neck"], cap=False)


def hanging(b, z0, z1, half, mat, grow, flare, bones, n=9, m=12):
    """Cloth panel down the front from the waist, half degrees to each side."""
    _, a, d, c = at_z(TORSO, 1.075)
    loops = []
    for i in range(n + 1):
        z, g = z0 + (z1 - z0) * i / n, grow + flare * (i / n) ** .8
        q = [rad(-90 - half + 2 * half * k / m) for k in range(m + 1)]
        loops.append([Vector(((a + g) * math.cos(t), c + (d + g * 1.9) * math.sin(t), z)) for t in q] + [Vector(((a + g - .006) * math.cos(t), c + (d + g * 1.9 - .006) * math.sin(t), z)) for t in q[::-1]])
    b.skin(loops, mat, bones)


def shoes(b, mat, top=.15):
    boots(b, mat, top)


def ankles(b, mat):
    """Trousers down to the shoe."""
    legs(b, mat, low=.36)
    for tag, sx in S.items():
        b.stack([(.112, .054, .064, .012), (.118, .061, .072, .012), (.20, .060, .070, .013), (.30, .059, .067, .013), (.40, .060, .066, .010)], mat, [f"shin_{tag}"], x=sx * .121, sides=28)


def resident(b, C):
    """Minds a nursery terrace: soft shirt with the sleeves pushed up, long apron, a cord always half finished."""
    ankles(b, C["dark"])
    shoes(b, C["boots"])
    b.stack(TORSO, C["shirt"], TRUNK, sides=40, per=3)
    skirt(b, .895, C["shirt"], .014)
    neckline(b, C["shirt"], ((1.600, .092), (1.632, .090), (1.640, .087), (1.634, .081), (1.606, .080)))
    sleeves(b, C["shirt"], end=.385)
    for tag in S:
        o, d = limb(tag)
        cuff(b, tag, .352, .392, .010, C["shirt"], [f"forearm_{tag}"])
        b.tube(o, d, [(.36, .047, .044), (.42, .049, .045), (.50, .040, .036), (FORE - .015, .0325, .0285), (FORE + .006, .031, .025)], C["skin"], [f"forearm_{tag}", f"hand_{tag}"], sides=20)
        hand(b, tag, C["skin"])
    patch(b, TORSO, 1.080, 1.475, -122, -58, .007, C["apron"], ["spine", "chest"], 12, 10)
    hanging(b, 1.085, .600, 62, C["apron"], .012, .030, HANG)
    b.band(TORSO, 1.066, 1.092, .017, C["cord"], ["hips", "spine"], 48)
    for sx in (-1, 1):                                                        # straps over the shoulders
        a = [surf(TORSO, z, rad(-90 + sx * (30 - 4 * k)), .005) for k, z in enumerate((1.465, 1.50, 1.535, 1.565, 1.588))]
        b.skin([[p + Vector((q, 0, 0)) + (p - Vector((0, .01, p.z - .02))).normalized() * n for q, n in ((-.016, -.006), (-.016, .003), (.016, .003), (.016, -.006))] for p in a], C["apron"], ["chest"])
    p, out = surf(TORSO, 1.074, rad(-52), .020), Vector((math.cos(rad(-52)), math.sin(rad(-52)), 0))      # the cord they are teaching with
    side = Vector((-out.y, out.x, 0))
    for q in (-.014, .014):
        cord(b, [p + side * (q + .006 * math.sin(k * .9 + q * 90)) + out * (.004 + .0032 * k) - Z * .015 * k for k in range(8 if q > 0 else 6)], C["cord"], ["hips"], knots=range(0, 8 if q > 0 else 6, 2 if q > 0 else 1))


def townsperson(b, C):
    """Makes and mends in the capital's workshops: ochre work shirt, heavy vest, neck cloth, a roll of tools."""
    legs(b, C["dark"], low=.29)
    boots(b, C["boots"], .34)
    b.stack(TORSO, C["shirt"], TRUNK, sides=40, per=3)
    skirt(b, .915, C["shirt"], .012)
    sleeves(b, C["shirt"])
    for tag in S:
        cuff(b, tag, FORE - .055, FORE - .014, .004, C["shirt"])
        hand(b, tag, C["skin"])
    rows = [(z, rx + .009, ry + .010, y) for z, rx, ry, y in catmull(TORSO, 3) if 1.09 <= z <= 1.575]      # vest, open at the front
    gap = 10
    loops = []
    for z, p, q, y in rows:
        g = gap + 16 * max(0, (z - 1.36) / .21)
        ang = [rad(-90 + g + (360 - 2 * g) * k / 34) for k in range(35)]
        loops.append([Vector((p * math.cos(a), y + q * math.sin(a), z)) for a in ang] + [Vector(((p - .013) * math.cos(a), y + (q - .014) * math.sin(a), z)) for a in ang[::-1]])
    b.skin(loops, C["vest"], TRUNK)
    for z in (1.14, 1.22, 1.30):                                              # toggles across the opening
        ends = [surf(TORSO, z, rad(-90 + s * 13), .016) for s in (-1, 1)]
        cord(b, [ends[0], (ends[0] + ends[1]) / 2 + Vector((0, -.006, 0)), ends[1]], C["cord"], ["spine", "chest"], .0036, (0, 2))
    neckline(b, C["cloth"], ((1.575, .118), (1.592, .121), (1.622, .108), (1.640, .096), (1.642, .088), (1.625, .081), (1.600, .080)))
    b.blob((.020, -.108, 1.590), (.026, .017, .022), C["cloth"], ["chest"])
    b.band(TORSO, 1.050, 1.092, .010, C["boots"], ["hips", "spine"], 48)
    a = rad(200)
    m = T(surf(TORSO, 1.040, a, .032)) @ Matrix.Rotation(a + math.pi / 2, 4, "Z")
    b.block(m, (.115, .040, .110), C["vest"], ["hips"], .010)                 # tool roll
    for i, (q, h) in enumerate(((-.036, .052), (-.012, .066), (.014, .046), (.037, .060))):
        o = m @ Vector((q, 0, .045))
        b.tube(o, Z, [(0, .0065, .0065), (h * .6, .0065, .0065), (h * .7, .009, .009), (h, .009, .009)], (C["cord"], C["boots"], C["cloth"], C["boots"])[i], ["hips"], sides=10, per=1)


def elder(b, C):
    """Past the fifteen years nobody planned beyond: long faded coat, thick shawl, and a cord with a knot for every year since."""
    ankles(b, C["dark"])
    shoes(b, C["boots"])
    b.stack(TORSO, C["shirt"], TRUNK, sides=40, per=3)
    skirt(b, .610, C["shirt"], .026, sides=32)                               # close, so its front lies on the lap when they sit
    patch(b, TORSO, 1.09, 1.58, -93, -87, .004, C["dark"], TRUNK, 20, 2, sink=.003)
    sleeves(b, C["shirt"])
    for tag in S:
        cuff(b, tag, FORE - .075, FORE - .010, .007, C["shirt"])
        hand(b, tag, C["skin"])
    b.band(TORSO, 1.056, 1.094, .010, C["dark"], ["hips", "spine"], 48)
    low = lambda a: 1.485 - .115 * max(-math.sin(a), 0) ** 2 - .125 * max(math.sin(a), 0) ** 2    # hangs front and back, clear of the arms
    turn = [2 * math.pi * k / 40 for k in range(40)]
    at = lambda a, u, n: surf(TORSO, 1.602 + (low(a) - 1.602) * u, a, n)
    b.skin([[at(a, u, n) for a in turn] for u, n in [(0, -.004), (0, .010), *((i / 8, .015) for i in range(1, 8)), (.985, .017), (1, .010), (.985, .002), (.90, -.004)]], C["cloth"], ["spine", "chest"], cap=False)
    neckline(b, C["cloth"], ((1.585, .118), (1.602, .120), (1.625, .106), (1.638, .096), (1.640, .088), (1.625, .081), (1.600, .080)))
    pts = []                                                                  # years, tied one at a time
    for i in range(25):
        u = (i - 12) / 12
        pts.append(surf(TORSO, 1.405 + .125 * abs(u) ** 1.6, rad(-90 + 40 * u), .023))
    cord(b, pts, C["cord"], ["chest"], .0040, range(1, 24, 2))


COLORS = dict(
    resident=dict(shirt=("Minder's shirt", (.135, .095, .130), 0, .88), dark=("Soft trousers", (.050, .046, .058), 0, .88), apron=("Apron cloth", (.44, .41, .30), 0, .88)),
    townsperson=dict(shirt=("Work shirt", (.34, .185, .050), 0, .88), dark=("Work trousers", (.060, .058, .056), 0, .88), vest=("Heavy vest", (.030, .036, .080), .05, .62), cloth=("Neck cloth", (.44, .43, .35), 0, .90)),
    elder=dict(shirt=("Faded coat", (.120, .100, .200), 0, .90), dark=("Dark cloth", (.045, .042, .052), 0, .88), cloth=("Heavy shawl", (.33, .23, .105), 0, .95)))
AGE = dict(resident="served", townsperson="served", elder="long_served")
MAKE = dict(resident=resident, townsperson=townsperson, elder=elder)
CALM = dict(resident=dict(gesture="open", gesture_size=.95, energy=.95, stride=.96, hem_fix=.9, arm_out=10),
            townsperson=dict(gesture="precise", energy=1.0, hem_fix=.9, arm_out=11),
            elder=dict(gesture="restrained", gesture_size=.7, energy=.5, stride=.72, cadence=.82, run_stride=.75, bounce=.7, arm_swing=.6, stoop=9, toe_out=11, hem_fix=.9, arm_out=12, clips={"Run": {"stoop": 12}}))


def build(kind):
    start()
    C, mats = paints("skin", "boots", "cord", **COLORS[kind])
    b = Body()
    MAKE[kind](b, C)
    rig, body = b.build("Kesh" + kind.capitalize(), mats)
    face = head(rig, AGE[kind])
    batch_mark(rig, face, mats[C["boots"]])
    for tag in S:
        attach(rig, f"Hand_{tag}", f"hand_{tag}", palm(tag))
    rig_clip(rig, "Greeting", [(1, stand()), (20, counted(1, 0)), (32, counted(1, 0)), (50, counted(1, 1)), (74, counted(1, 1)), (100, stand())])
    os.makedirs(os.path.join(HERE, "civilians"), exist_ok=True)
    file = os.path.join("civilians", "kesh_" + kind)
    export_rig(rig, file, 100)
    path = os.path.join(HERE, file + ".glb")
    move(path, path, {**HOW, **CALM[kind]})
    n = 0
    for o in (body, face):
        o.data.calc_loop_triangles()
        n += len(o.data.loop_triangles)
    print("BUILD OK", file, "triangles", n, "materials", len(body.data.materials) + 1)


def pictures(only, out):
    want = lambda k: not only or k in only
    scene = start()
    if want("60_civilians"):
        cam = studio()
        for file, x, yaw, clip, f, face in (("civilians/kesh_resident.glb", -1.30, 13, "Idle", 40, dict(smile=.5)), ("kesh_crew.glb", -.43, 4, "Idle", 1, {}),
                                            ("civilians/kesh_townsperson.glb", .43, -4, "Idle", 70, dict(smile=.3)), ("civilians/kesh_elder.glb", 1.30, -13, "Idle", 20, dict(smile=.35))):
            rig = person(file)
            strike(rig, clip, f)
            say(rig, **face)
            frozen(rig, standing(x, 0, 0, yaw))
        view(cam, out, "60_civilians", (0, -7.6, 1.45), (0, 0, .985), 68, (1600, 900))


if __name__ == "__main__":
    ONLY, OUT = options(sys.argv)
    for kind in MAKE:
        if kind in sys.argv:
            build(kind)
    if "pictures" in sys.argv:
        pictures(ONLY, OUT)
