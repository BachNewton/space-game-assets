"""Builds small things that belong to one person and matter in a story.  python make.py keepsakes [name ...]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if "--list" in sys.argv:                                               # without Blender
    sys.exit(print("hallin_player", "hallin_letters"))
import kit  # noqa: E402
from kit import *  # noqa: E402,F401,F403

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = ""


def hallin_player():
    """The recorder of a rescue watch: cast for mittens, with one large key. Mended twice, by whoever had what at hand. Lies with its key toward whoever uses it (-Y)."""
    a = Asset("hallin_player", OUT, 2048, .75, .45, 74)
    slate = mat("paint", (.050, .078, .098), rough=.48, chip=3.0, rust=.15)
    lid = mat("paint", (.155, .150, .135), rough=.55, chip=2.0, rust=.1)          # the upper shell is from another one
    dark, brass = mat("plastic", (.016, .016, .018), rough=.6), mat("metal", (.50, .33, .13), rough=.34, tarnish=.6)
    steel, cord = mat("metal", (.50, .50, .49), rough=.36, tarnish=.4), mat("cloth", (.34, .25, .14), thread=.5, fuzz=.8)
    W, D_ = .105, .130
    b = Part("Body")
    b.prism(rounded(W, D_, .016, 10), .0160, slate, T(0, 0, .0014), .0028, 4)
    b.prism(rounded(W - .0040, D_ - .0040, .0140, 10), .0020, dark, T(0, 0, .0166), 0)
    key, eye = rounded(.0420, .0340, .0068, 8), ngon(40, .0125)
    move = lambda o, x, y: [(px + x, py + y) for px, py in o]          # noqa: E731
    slots = [move(rounded(.0042, .0200, .0020, 5), -.0300 + .0100 * i, .0390) for i in range(7)]
    b.slab(rounded(W, D_, .016, 10), [move(key, 0, -.0120), move(eye, -.0360, -.0120), *slots], .0142, lid, .0100, at=T(0, 0, .0184))
    b.tube([(x, y, .0326) for x, y in rounded(W - .0005, D_ - .0005, .0158, 10)], .0016, lid, 8, closed=True)       # its rolled rim
    for x, y in ((-1, -1), (1, -1), (-1, 1), (1, 1)):                  # feet
        b.lathe([(0, 0), (.0062, 0), (.0070, .0008), (.0070, .0020), (0, .0020)], dark, T(x * .038, y * .050, 0), 24)
    # a broken corner, held by a brass plate and screws that don't match
    b.prism([(-.0160, -.0125), (.0150, -.0135), (.0165, .0095), (.0020, .0135), (-.0150, .0125)], .0013, brass, T(.0330, .0470, .0325), .0004)
    for i, (x, y) in enumerate(((.0225, .0395), (.0440, .0385), (.0235, .0545), (.0425, .0505))):
        b.bolt((x, y, .0338), Z, .0022 if i != 2 else .0029, steel if i != 1 else brass, "slot" if i != 2 else "hex")
    # cord wound round the near end, where the shells no longer hold together
    for i in range(4):
        y, n = -.0480 - .0026 * i, 15
        ring = [(x, y + .0007 * math.sin(3 * k + i), .0172 + z) for k, (x, z) in enumerate(rounded(W + .0026, .0344, .0040, 4))]
        b.tube(ring, .00125, cord, 8, closed=True)
    b.lathe([(.0125, .0318), (.0155, .0318), (.0155, .0334), (.0148, .0340), (.0130, .0340), (.0125, .0334), (.0125, .0318)], brass, T(-.0360, -.0120, 0), 48, cap=False)
    b.lathe([(.0034, .0318), (.0046, .0318), (.0046, .0334), (.0034, .0340)], brass, T(.0365, -.0120, 0), 32, cap=False)
    b.lathe([(0, .0322), (.0033, .0322), (.0030, .0340), (.0016, .0350), (0, .0353)], mat("light", (.95, .48, .12), label="Pilot", glow=1.2), T(.0365, -.0120, 0), 32)
    decal(b, "num:19:pale", (.0365, -.0260, .0326), Z, Y, .012, .006, .001, worn=.5)
    decal(b, "script:hallin:31:pale", (0, -D_ / 2, .0100), -Y, Z, .060, .0070, .002, worn=.45)
    r = Part("Reel", at=(-.0360, -.0120, .0236))
    r.lathe([(.0018, 0), (.0110, 0), (.0110, .0012), (.0018, .0012)], steel, seg=48)
    r.lathe([(.0045, .0012), (.0098, .0012), (.0098, .0050), (.0045, .0050)], mat("plastic", (.030, .014, .010), rough=.28), seg=48)
    for k in range(3):
        r.box((.0070, .0016, .0012), T(0, 0, .0056) @ R(120 * k, "Z") @ T(.0050, 0, 0), steel, .0003, 1)
    r.lathe([(0, .0012), (.0030, .0012), (.0030, .0068), (.0022, .0074), (0, .0074)], brass, seg=24)
    g = Part("Window")
    g.lathe([(0, .0329), (.0124, .0329), (.0124, .0335), (0, .0341)], mat("glass", (.80, .82, .78), alpha=.12, rough=.12), T(-.0360, -.0120, 0), 40)
    k_ = Part("Key", at=(0, -.0120, .0300))                            # bone-pale, and hollowed where a finger has lain for 38 years without pressing
    bone, rubbed = mat("plastic", (.40, .345, .245), rough=.50, grain=.5), mat("plastic", (.47, .415, .305), rough=.17, grain=0)
    dish = lambda p: np.maximum(brick(p, (.0380, .0300, .0140), .0028, (0, 0, .0020)), .0330 - np.linalg.norm(p - np.array([.0010, -.0005, .0396]), axis=1))       # noqa: E731
    k_.solid(dish, (-.0200, -.0160, -.0060), (.0200, .0160, .0100), .0010, bone, which=lambda c: np.where((c[:, 2] > .0040) & (np.hypot((c[:, 0] - .0010) / 1.25, c[:, 1] + .0005) + .0006 * np.sin(c[:, 0] * 900) < .0088), rubbed, bone))
    clip("Press", k_, "location", [(0, (0, -.0120, .0300)), (.12, (0, -.0120, .0280)), (.55, (0, -.0120, .0280)), (.70, (0, -.0120, .0300))])
    clip("Play", r, "rotation_euler", [(0, (0, 0, 0)), (1.3333, (0, 0, -120)), (2.6667, (0, 0, -240)), (4, (0, 0, -360))], linear=True)
    hull_all()
    mark("Touch_Key", (0, -.0120, .0366), (0, -1, 0), (0, 0, 1), k_)
    mark("Sound_01", (0, .0390, .0340), (0, -1, 0), (0, 0, 1))
    grip("Grip_Main", (0, 0, .0170), -Y, X)


def hallin_letters():
    """Thirty-eight winters of letters from one family, tied with cord so often that it has cut into the edges."""
    a = Asset("hallin_letters", OUT, 2048, .5, .3, 38)
    rng = random.Random(38)
    b = Part("Body", sharp=50)
    W, D_, z = .152, .106, 0.0
    papers = [mat("paper", c, age=g, wear=.6) for c, g in (((.56, .50, .38), .75), ((.60, .56, .46), .45), ((.50, .47, .41), .6), ((.42, .46, .47), .4))]
    n = 17
    for i in range(n):
        t = rng.uniform(.0014, .0027)
        w, d = W - rng.choice((0, 0, .006, .012)), D_ - rng.choice((0, 0, .004, .009))
        m = T(rng.uniform(-.0022, .0022), rng.uniform(-.0022, .0022), 0) @ R(rng.uniform(-1.6, 1.6), "Z")
        up, bow = z, .0016 * i / n

        def leaf(u, v, w=w, d=d, up=up, t=t, bow=bow):
            u, v = (.5 + abs(2 * q - 1) ** 1.6 * (.5 if q > .5 else -.5) for q in (u, v))      # finer where the cord presses in
            x, y = (u - .5) * w, (v - .5) * d
            tied = .0011 * i / n * (math.exp(-(x / .005) ** 2) + math.exp(-(y / .005) ** 2))      # the cord presses in
            return x, y, up + t / 2 + bow * ((2 * u - 1) ** 2 + .6 * (2 * v - 1) ** 2) - tied
        b.sheet(leaf, *((16, 12) if i < n - 1 else (32, 24)), papers[rng.choice((0, 0, 1, 1, 2, 3)) if i < n - 1 else 1], t - .0002, m)
        z += t
    top = lambda x, y: z + .0016 * ((2 * x / W) ** 2 + .6 * (2 * y / D_) ** 2) - .0011 * (math.exp(-(x / .005) ** 2) + math.exp(-(y / .005) ** 2))      # noqa: E731
    decal(b, "script:hallin:5:ink", (.020, -.016, z), Z, Y, .066, .0085, .005, worn=.15)
    decal(b, "script:hallin:11:ink", (.014, -.030, z), Z, Y, .054, .0080, .005, worn=.15)
    decal(b, "seal:hallin:5:stamp", (.052, .030, z), Z, (.15, 1, 0), .026, .026, .006, worn=.5, ink=.8)
    c = Part("Cord")
    line = mat("cloth", (.36, .27, .16), thread=.45, fuzz=.9)
    r = .00115
    for s in (0, 1):                                                   # once along and once across
        H = (W if s == 0 else D_) / 2 + .0016
        flat = lambda q: (q, 0) if s == 0 else (0, q)                  # noqa: E731
        path = [(*flat(q), top(*flat(q)) + r * (.9 if s == 0 else 2.6)) for q in np.linspace(-H + .003, H - .003, 30)]
        path += [(*flat(H), z * f) for f in (.92, .6, .3, .06)] + [(*flat(q), -r * .2 + .0006) for q in np.linspace(H - .004, -H + .004, 8)] + [(*flat(-H), z * f) for f in (.06, .3, .6, .92)]
        c.tube(path, r, line, 10, closed=True)
    h = top(0, 0) + .0034
    c.solid(lambda p: np.linalg.norm((p - np.array([0, 0, h])) / [1.25, 1, .8], axis=1) - .0034, (-.006, -.006, h - .005), (.006, .006, h + .005), .0006, line)
    for s, (long, wide, lean) in ((1, (.030, .011, .25)), (-1, (.026, .012, -.35))):       # a bow, and two loose ends
        c.tube([(s * long * math.sin(q / 2) ** 1.0 * math.cos(lean) - wide * math.sin(q) * math.sin(lean) * .9, s * long * math.sin(q / 2) * math.sin(lean) + wide * math.sin(q) * .55, h + .0012 + .0042 * math.sin(q / 2) ** 2 - .0030 * math.sin(q / 2) ** 6) for q in np.linspace(.12, TAU - .12, 26)], r, line, 10)
        end = [(s * (.003 + .030 * f), -.002 - .026 * f - s * .008 * f * f, 0) for f in np.linspace(0, 1, 16)]
        c.tube([(x, y, top(x, y) + r * 1.1 + .0030 * math.exp(-i / 2)) for i, (x, y, _) in enumerate(end)], r, line, 10)
    hull_all()
    grip("Grip_Main", (W / 2 - .02, 0, z / 2), X, Y)


ALL = dict(hallin_player=hallin_player, hallin_letters=hallin_letters)


def make(n):
    global OUT
    OUT = os.path.join(HERE, "keepsakes", n + ".glb")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    ALL[n]()
    kit.finish()


if __name__ == "__main__":
    kit.build([a for a in sys.argv if a in ALL] or list(ALL), make)
