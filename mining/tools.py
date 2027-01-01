"""Builds what a miner works with: a hand drill, a survey stake, a mining drone, and two heads for a ship: a beam and a collector.

    python ../trade/make.py tools [hand_drill mining_beam ore_collector mining_drone survey_stake]

The ship's heads take the place of a tractor head or a gun: set their transform to the ship's Tractor_nn or Muzzle_nn marker. They work along -Y and reach
back to the hull along +Y.
"""
import os
import sys

ALL = "hand_drill mining_beam ore_collector mining_drone survey_stake".split()
if "--list" in sys.argv:
    sys.exit(print(*ALL))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "trade"))
import kit  # noqa: E402
from goods_a import BRASS, GOLD, steel, rubber  # noqa: E402
from kit import *  # noqa: E402,F403

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = ""
YELLOW, GREY, DARK = (.56, .30, .022), (.20, .21, .22), (.034, .036, .040)
ring = lambda n, r, t=0.0: [(r * math.cos(TAU * k / n + t), r * math.sin(TAU * k / n + t)) for k in range(n)]     # noqa: E731
FRONT = R(90, "X")                                                     # its Z runs to the front (-Y), its Y up


def turning(name, parts, deg, secs=2.0, axis=2, parent_rot=(0, 0, 0)):
    """An endless turn, a whole number of rounds."""
    for p in parts:
        p.ob.rotation_mode = "ZYX"                                     # turns about its own axis, whichever way it points
        keys = []
        for i in range(5):
            r = list(parent_rot)
            r[axis] += deg * i / 4
            keys.append((secs * i / 4, tuple(r)))
        clip(name, p, "rotation_euler", keys, linear=True)


def hand_drill():
    """A core drill for two hands in suit gloves: 0.72 m long and about 7 kg. The bit cuts a ring and draws the dust off through the shroud."""
    Asset("hand_drill", OUT, 4096, .60, .45, 41)
    body_, dk = mat("paint", GREY, rough=.44, chip=2.2), mat("cast", DARK, rough=.55)
    yl, s = mat("paint", YELLOW, rough=.42, chip=2.0), steel()
    grip_, br = mat("plastic", (.020, .021, .023), rough=.74), mat("metal", BRASS, rough=.3, tarnish=.5)
    b = Part("Body", sharp=42)
    zc = .098                                                          # height of the barrel over the grip
    ax = T(0, 0, zc) @ FRONT
    # motor and gears
    b.lathe([(0, -.112), (.030, -.112), (.040, -.106), (.045, -.094), (.045, -.030), (.047, -.028), (.047, .016), (.045, .018), (.045, .150), (.049, .154), (.049, .186), (.043, .196), (.034, .214), (.034, .228), (.027, .232), (.016, .232)],
            [dk, dk, dk, dk, body_, body_, body_, body_, dk, dk, dk, s, s, s, s], ax, 64)
    for k in range(18):                                                # cooling ribs
        t = TAU * k / 18
        if math.sin(t) > -.55:
            b.box((.007, .0032, .105), ax @ Matrix.Rotation(t, 4, "Z") @ T(.0465, 0, .083), dk, .0012, 1)
    for k in range(6):
        t = TAU * (k + .5) / 6
        b.bolt(ax @ Vector((.0485 * math.cos(t) * .86, .0485 * math.sin(t) * .86, .1885)), (0, -1, 0), .0038, s, "round", .003)
    b.box((.030, .150, .014), (0, -.015, zc + .047), body_, .004, 3)     # top rail, with a sight notch and lamp
    for y in (.048, -.080):
        b.box((.010, .012, .012), (0, y, zc + .058), dk, .002, 2)
    b.box((.0028, .013, .006), (0, .048, zc + .0655), dk, 0)
    # closed rear handle, large enough for a glove
    b.box((.040, .060, .030), (0, .038, zc - .036), body_, .007, 3)
    b.loft([[(x, y * 1.0 + .004 + (z + .005) * .16, z) for x, y in super_(w, d, 2.8, 24)] for z, w, d in ((-.060, .034, .046), (-.045, .034, .043), (-.015, .0365, .0455), (.020, .034, .042), (.045, .035, .048), (.066, .038, .056))], grip_)
    for k in range(7):
        z = -.040 + k * .012
        b.loft([[(x, y + .004 + (z + .005) * .16, z + dz) for x, y in super_(w + .0016, d + .0016, 2.8, 24)] for dz, w, d in ((-.0024, .0335, .0430), (-.0010, .0350, .0445), (.0010, .0350, .0445), (.0024, .0335, .0430))], grip_, cap=False)
    b.tube(curve([(0, -.064, zc - .048), (0, -.074, .022), (0, -.074, -.030), (0, -.062, -.062), (0, -.030, -.073), (0, .012, -.073)], 7), .0068, body_, 14, flat=1.25)     # guard
    tr = Part("Trigger", at=(0, -.030, .034))
    tr.box((.017, .012, .046), (0, 0, -.014), yl, .004, 3)
    # cell, below and behind
    b.box((.062, .112, .024), (0, .018, -.082), dk, .005, 3)
    b.box((.050, .060, .020), (0, .106, zc - .004), dk, .006, 3)
    b.tube(curve([(0, .128, zc - .010), (0, .142, .050), (0, .130, -.020), (0, .098, -.066), (0, .068, -.082)], 6), .0085, rubber(), 12)
    c = Part("Cell", at=(0, .012, -.0945))
    c.loft([[(x, y, z) for x, y in rounded(.074 - q, .134 - q, .010, 4)] for z, q in ((0, .004), (-.003, 0), (-.050, 0), (-.056, .006), (-.058, .014))], body_)
    c.box((.0752, .020, .034), (0, -.030, -.026), yl, .001, 1)
    c.box((.030, .006, .010), (0, .068, -.020), dk, .002, 2)
    for k in range(4):
        c.box((.0008, .007, .005), (.0371, .012 + k * .011, -.030), mat("light", (.20, .80, .35), glow=2.0, label="Light_Charge"), 0)
    decal(c, "num:48:pale", (.037, .034, -.043), X, Z, .022, .011, .003, worn=.5)
    # front handle, on either side
    b.cyl((-.050, -.132, zc), (.050, -.132, zc), .022, dk, seg=32)
    fx = -.058
    b.lathe([(.049, .100), (.054, .102), (.054, .136), (.049, .138)], s, ax, 64, cap=False)
    b.cyl((fx + .004, -.120, zc), (fx - .010, -.120, zc), .017, s)
    b.cyl((fx - .008, -.120, zc), (fx - .135, -.120, zc), .0165, grip_, seg=28, bevel=.005)
    for k in range(8):
        b.lathe([(.0165, -.0024), (.0180, -.0010), (.0180, .0010), (.0165, .0024)], grip_, along((fx - .022 - k * .0135, -.120, zc), (fx - 1, -.120, zc)), 28, cap=False)
    b.lathe([(.016, 0), (.0235, .002), (.0235, .007), (.018, .011), (0, .012)], dk, along((fx - .133, -.120, zc), (fx - 1, -.120, zc)), 28)
    b.bolt((.054, -.120, zc), X, .009, s, "hex", .008)
    # depth stop and lamp
    b.cyl((.034, -.090, zc + .044), (.034, -.400, zc + .044), .0038, s, seg=14)
    b.box((.016, .024, .020), (.034, -.140, zc + .044), dk, .003, 2)
    b.cyl((.034, -.398, zc + .044), (.034, -.410, zc + .044), .007, yl)
    b.cyl((0, -.096, zc + .060), (0, -.128, zc + .060), .013, dk)
    b.cyl((0, -.1275, zc + .060), (0, -.1295, zc + .060), .0105, mat("light", (1.0, .93, .80), glow=6, label="Light_Work"), seg=28)
    # readout for depth and hardness, turned to the one who holds it
    m = T(0, .082, zc + .040) @ R(-38, "X") @ T(0, 0, .010)
    b.box((.062, .046, .018), m, dk, .005, 3)
    b.box((.050, .034, .0006), m @ T(0, 0, .0090), mat("plastic", (.004, .006, .008), rough=.14, grain=0), 0)
    lit = mat("light", (1.0, .52, .12), glow=2.2, label="Light_Readout")
    for k in range(9):
        b.box((.0034, .003 + .012 * abs(math.sin(k * 1.3 + .6)), .0003), m @ T(-.019 + k * .0047, -.008 + .006 * abs(math.sin(k * 1.3 + .6)), .0095), lit, 0)
    # shroud against dust
    b.lathe([(.036, .222), (.039, .224), (.039, .240), (.036, .242)], yl, ax, 48, cap=False)
    for k in range(5):
        z = .242 + k * .009
        b.lathe([(.0345, z), (.0385, z + .0035), (.0385, z + .0055), (.0345, z + .009)], grip_, ax, 48, cap=False)
    b.lathe([(.0345, .287), (.0375, .288), (.0375, .296), (.030, .297), (.030, .230)], dk, ax, 48, cap=False)
    b.tube(curve([(.020, -.262, zc - .030), (.030, -.240, zc - .052), (.036, -.180, zc - .060), (.034, -.110, zc - .058), (.030, -.060, zc - .046)], 7), .0085, rubber(), 12)
    # bit
    bt = Part("Bit", at=(0, -.232, zc), rot=(90, 0, 0), sharp=35)
    bt.lathe([(.016, -.004), (.024, 0), (.025, .004), (.025, .034), (.020, .040), (.0165, .044), (.0165, .256), (.0185, .258), (.0185, .276), (.0150, .276), (.0150, .050), (0, .050)], [dk, dk, dk, dk, s, s, s, s, s, s, s], seg=48)
    for k in range(6):
        t = TAU * k / 6
        bt.box((.006, .010, .010), Matrix.Rotation(t, 4, "Z") @ T(.0255, 0, .020), s, .0015, 1)
    for st in (0, 1):                                                  # two flights that carry the dust back
        pts = [(.0172 * math.cos(a * 1.0), .0172 * math.sin(a), .050 + .205 * i / 90) for i in range(91) for a in [TAU * 4 * i / 90 + st * math.pi]]
        bt.tube(pts, .0016, s, 6)
    for k in range(8):                                                 # teeth
        t = TAU * k / 8
        bt.box((.0050, .0062, .0085), Matrix.Rotation(t, 4, "Z") @ T(.0170, 0, .2785), mat("metal", (.24, .24, .255), rough=.22, tarnish=.1), .0008, 1)
    decal(b, "plate:none:7:grey", (.0452, -.040, zc), X, Z, .060, .026, .02, worn=.5)
    decal(b, "sign:ore:pale", (-.0452, -.030, zc), -X, Z, .034, .034, .02, worn=.6)
    turning("Work", [bt], 360 * 6, 2.0, 2, (90, 0, 0))
    clip("Reload", c, "location", [(0, (0, .012, -.0945)), (.25, (0, .012, -.108)), (.6, (0, .030, -.33)), (1.2, (0, .030, -.33)), (1.6, (0, .012, -.108)), (1.8, (0, .012, -.0945))])
    clip("Trigger_Pull", tr, "location", [(0, (0, -.030, .034)), (.1, (0, -.023, .034)), (.4, (0, -.023, .034)), (.5, (0, -.030, .034))])
    grip("Grip_Main", (0, .004, 0), (0, -1, 0), Z)
    grip("Grip_Off", (fx - .070, -.120, zc), (0, -1, 0), (-1, 0, 0))
    mark("Muzzle", (0, -.512, zc))
    mark("Sight", (0, .048, zc + .067))
    mark("Holster", (0, .02, zc + .047), (0, -1, 0))
    hull_all(parts=[b, c, bt])


def base(b, dk, s, hull_, r=2.38):
    """The foot that both of the ship's heads share: a collar on the hull with its bolts and cables."""
    ax = T(0, 1.30, 0) @ FRONT                                         # 0 at the hull side
    b.lathe([(r - .30, 0), (r, 0), (r + .02, .03), (r + .02, .20), (r - .05, .30), (r - .22, .34), (r - .30, .34)], [dk, dk, hull_, hull_, hull_, hull_], ax, 128, cap=False)
    b.lathe([(0, .05), (r - .29, .05), (r - .29, .26), (0, .26)], dk, ax, 128, cap=False)
    for k in range(36):
        t = TAU * k / 36
        b.bolt(ax @ Vector(((r - .14) * math.cos(t), (r - .14) * math.sin(t), .322)), (0, -1, 0), .038, s, "hex", .045)
    return ax


def mining_beam():
    """Cuts rock by heating it along a line until it parts."""
    Asset("mining_beam", OUT, 4096, .55, .45, 43)
    hull_, dk, s = mat("paint", (.36, .37, .37), rough=.46, chip=9), mat("cast", DARK, rough=.52), steel()
    yl, cu = mat("paint", YELLOW, rough=.44, chip=9), mat("metal", (.52, .24, .12), rough=.34, tarnish=.55)
    hot = mat("metal", (.30, .29, .28), rough=.36, heat=.28, tarnish=.5, soot=[[0, -1.55, 0, 1.1, .8]])
    b = Part("Base", sharp=40)
    ax = base(b, dk, s, hull_)
    b.lathe([(1.55, .30), (1.62, .34), (1.62, .44), (1.50, .50), (1.20, .50)], dk, ax, 128, cap=False)
    for k in range(3):                                                 # conduits
        t = TAU * k / 3 + .3
        for dt in (-.075, 0, .075):
            a = t + dt
            b.tube(curve([ax @ Vector((q * math.cos(a), q * math.sin(a), z)) for q, z in ((2.16, .26), (2.12, .46), (1.90, .56), (1.62, .50), (1.50, .44))], 6), .042, rubber() if dt else cu, 12)
    y = Part("Yoke", at=(0, .80, 0), rot=(90, 0, 0), sharp=40)         # turns on the collar; its Z runs to the front
    y.lathe([(0, .0), (1.44, .0), (1.48, .04), (1.48, .20), (1.40, .27), (.70, .30), (0, .30)], [dk, dk, hull_, hull_, hull_, dk], seg=128)
    for sx in (-1, 1):
        o = [(-.62, .20), (.62, .20), (.56, .62), (.34, 1.02), (.22, 1.16), (-.22, 1.16), (-.34, 1.02), (-.56, .62)]
        y.prism(o, .24, hull_, T(sx * 1.16 - .12, 0, 0) @ Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))), .035, 3)
        y.cyl((sx * .96, 0, .92), (sx * 1.40, 0, .92), .25, dk, seg=48, bevel=.02)
        for k in range(8):
            t = TAU * k / 8
            y.bolt((sx * 1.40, .18 * math.cos(t), .92 + .18 * math.sin(t)), (sx, 0, 0), .024, s, "hex")
        y.box((.05, .74, .16), (sx * 1.29, 0, .44), yl, .012, 2)
        y.cyl((sx * .80, -.62, .28), (sx * .86, -.36, .80), .060, s, seg=24)   # the ram that tilts it
        y.cyl((sx * .80, -.62, .26), (sx * .83, -.49, .55), .095, dk, seg=28)
    g = Part("Beam", y, at=(0, 0, .92), sharp=40)                      # tilts between the arms
    g.lathe([(0, -.46), (.34, -.46), (.52, -.38), (.62, -.24), (.66, -.06), (.66, .26), (.70, .28), (.70, .46), (.62, .50), (.56, .74), (.56, .80), (.60, .82), (.60, .92), (.54, .96), (.44, 1.14), (.40, 1.16), (.36, 1.15), (.36, .88), (0, .86)],
            [dk, dk, hull_, hull_, hull_, dk, dk, dk, dk, hot, hot, hot, hot, hot, hot, hot, hot, dk], seg=96)
    for k in range(20):
        t = TAU * k / 20
        g.box((.07, .030, .27), Matrix.Rotation(t, 4, "Z") @ T(.685, 0, .10), dk, .008, 2)
    for k in range(5):
        g.lathe([(.60 - k * .010, .53 + k * .045), (.63 - k * .010, .54 + k * .045), (.63 - k * .010, .56 + k * .045), (.60 - k * .010, .57 + k * .045)], cu, seg=96, cap=False)
    for k in range(4):                                                 # coolant
        t = TAU * (k + .5) / 4
        p = lambda q, z, t=t: (q * math.cos(t), q * math.sin(t), z)    # noqa: E731
        g.tube(curve([p(.50, -.40), p(.70, -.36), p(.80, -.20), p(.80, .34), p(.76, .56), p(.60, .70)], 6), .040, s, 12)
        for z in (-.12, .22):
            g.box((.14, .11, .05), Matrix.Rotation(t, 4, "Z") @ T(.755, 0, z), dk, .01, 2)
    v = Part("Lens", g, at=(0, 0, .90), sharp=40)                      # six jaws that gather the beam, and turn with it
    v.lathe([(.18, .0), (.34, .0), (.345, .05), (.30, .09), (.18, .09), (.18, .0)], s, seg=72)
    for k in range(6):
        m = Matrix.Rotation(TAU * k / 6, 4, "Z")
        v.loft([[(x, yy, z) for x, yy in ((a - .05, -w), (a + .05, -w), (a + .05, w), (a - .05, w))] for z, a, w in ((.04, .275, .070), (.22, .255, .058), (.36, .190, .036), (.41, .150, .020))], hot, at=m)
        v.box((.028, .020, .20), m @ T(.200, 0, .16) @ R(8, "Y"), mat("light", (1.0, .34, .08), glow=4.0, label="Light_Emitter"), .004, 1)
    v.lathe([(0, .030), (.10, .034), (.165, .020)], mat("light", (1.0, .55, .22), glow=5.0, label="Light_Core"), seg=48, cap=False)
    decal(y, "stripes:yellow:ink:14", (0, -1.02, .2995), Z, Y, 1.1, .15, .03, worn=.6)
    decal(y, "num:02:pale", (1.281, 0, .74), X, Z, .34, .12, .03, worn=.6)
    decal(y, "danger:blast", (-1.281, 0, .74), -X, Z, .24, .24, .03, worn=.6)
    turning("Work", [v], 360 * 2, 2.0)
    y.ob.rotation_mode = "ZYX"
    clip("Deploy", y, "rotation_euler", [(0, (90, 0, 0)), (2.0, (90, 0, 90))])
    mark("Muzzle_01", (0, 0, .46), (0, 0, 1), (0, 1, 0), v)
    mark("Mount", (0, 0, 0))
    bpy.context.view_layer.update()
    hull([b.ob.matrix_world @ q.co for q in b.bm.verts])
    hull([q.co for q in y.bm.verts if q.co.z < .31], y)
    for sx in (-1, 1):
        hull([q.co for q in y.bm.verts if q.co.x * sx > .9 and q.co.z > .2], y)
    hull([q.co for q in g.bm.verts], g)
    hull([q.co for q in v.bm.verts], v)


def ore_collector():
    """Takes the loose rock in: a mouth with six flaps, and two toothed rollers that break what is too large."""
    Asset("ore_collector", OUT, 4096, .65, .55, 45)
    hull_, dk, s = mat("paint", (.36, .37, .37), rough=.48, chip=10, rust=.15), mat("cast", DARK, rough=.52), steel()
    yl, iron = mat("paint", YELLOW, rough=.46, chip=10), mat("cast", (.16, .155, .15), rough=.40, rust=.15)
    b = Part("Base", sharp=40)
    ax = base(b, dk, s, hull_)
    ring_ = [(2.00, .32), (1.90, .60), (1.72, .84), (1.62, 1.18), (1.66, 1.24), (1.66, 1.42), (1.56, 1.44), (1.50, 1.40), (1.44, 1.10), (1.10, .62), (1.02, .30)]
    b.lathe(ring_, [hull_, hull_, hull_, dk, dk, dk, dk, iron, iron, iron], ax, 96, cap=False)
    for k in range(12):
        t = TAU * (k + .5) / 12
        m = ax @ Matrix.Rotation(t, 4, "Z")
        b.loft([[(x, w, z) for x, w in ((a, -.035), (a + .16, -.035), (a + .16, .035), (a, .035))] for z, a in ((.32, 1.94), (.60, 1.84), (.84, 1.66), (1.16, 1.56))], hull_, at=m)
    for k in range(18):
        t = TAU * k / 18
        b.bolt(ax @ Vector((1.61 * math.cos(t), 1.61 * math.sin(t), 1.43)), (0, -1, 0), .030, s, "hex")
    b.lathe([(0, .27), (1.06, .27), (1.06, .31), (0, .31)], mat("plastic", (.006, .006, .006), rough=.95), ax, 64, cap=False)
    rollers = []
    for k, x in enumerate((-.47, .47)):                                # rollers
        r_ = Part(f"Roller_{k + 1:02d}", at=(x, .44, 0), sharp=35)
        r_.cyl((0, 0, -1.08), (0, 0, 1.08), .30, iron, seg=48, bevel=.02)
        for j in range(9):
            for i in range(7):
                a = TAU * (i + (j % 2) * .5 + k * .25) / 7
                m = Matrix.Rotation(a, 4, "Z") @ T(.28, 0, -.92 + j * .23)
                r_.loft([[(z, yy, w) for yy, w in ((-p, -q), (p, -q), (p, q), (-p, q))] for z, p, q in ((0, .085, .070), (.10, .060, .055), (.165, .022, .030))], iron, at=m)
        for e in (-1, 1):
            b.cyl((x, .44, e * 1.07), (x, .44, e * 1.22), .15, dk, seg=36)
        rollers.append(r_)
    flaps = []
    for k in range(6):                                                 # flaps, spread while it gathers and folded in flight
        t = TAU * (k + .5) / 6
        f = Part(f"Flap_{k + 1:02d}", at=ax @ Vector((1.66 * math.cos(t), 1.66 * math.sin(t), 1.33)), sharp=40)
        fr = Matrix.Rotation(-t, 4, "Y")                               # X outward, Y back, Z along the rim
        f.m = fr
        out = [(-.60, 0), (.60, 0), (.80, 1.0), (.70, 1.14), (-.70, 1.14), (-.80, 1.0)]
        lean = R(-28, "Z")
        pm = lean @ Matrix(((0, 0, 1, 0), (0, -1, 0, 0), (1, 0, 0, 0), (0, 0, 0, 1)))
        f.prism([(x, y + .06) for x, y in out], .055, hull_, pm @ T(0, 0, -.0275), .015, 2)
        for x in (-.44, 0, .44):
            f.box((.075, 1.02, .050), pm @ T(x * 1.10, .62, .050), dk, .012, 2)
        f.box((1.36, .09, .065), pm @ T(0, 1.14, .0), yl, .015, 2)
        for i in range(7):                                             # worn teeth at the rim
            f.box((.10, .10, .048), pm @ T(-.57 + i * .19, 1.215, 0), iron, .014, 2)
        for x in (-.42, .42):
            f.cyl((0, 0, x - .12), (0, 0, x + .12), .062, s, seg=28)
        f.cyl(pm @ Vector((0, .58, .07)), pm @ Vector((0, .30, .17)), .040, s, seg=20)
        decal(f, "stripes:yellow:ink:11", fr @ lean @ Vector((-.0275, -.90, 0)), fr.to_3x3() @ (lean.to_3x3() @ -X), fr.to_3x3() @ (lean.to_3x3() @ -Y), 1.2, .12, .03, worn=.7)
        f.m = Matrix()
        # folded: turned in about its hinge (the tangent)
        q = [Quaternion(fr.to_3x3() @ Z, math.radians(a)) for a in (0, 74)]
        flaps.append((f, q))
    for f, q in flaps:
        f.ob.rotation_mode = "QUATERNION"
        clip("Open", f, "rotation_quaternion", [(0, tuple(q[1])), (1.8, tuple(q[0]))])
    for k, r_ in enumerate(rollers):
        turning("Work", [r_], 360 if k == 0 else -360, 4.0)
    lamp = mat("light", (1.0, .90, .75), glow=6, label="Light_Work")
    for k in range(6):
        t = TAU * k / 6
        m = ax @ T(1.80 * math.cos(t), 1.80 * math.sin(t), 1.16)
        b.box((.20, .20, .16), m, dk, .03, 3)
        b.cyl(m @ Vector((0, 0, .075)), m @ Vector((0, 0, .090)), .072, lamp, seg=32)
    mark("Intake_01", (0, -.13, 0))
    mark("Mount", (0, 0, 0))
    for k in range(12):
        t0, t1 = TAU * k / 12, TAU * (k + 1) / 12
        hull([ax @ Vector((q * math.cos(t), q * math.sin(t), z)) for t in (t0, t1) for q, z in ((2.38, 0), (2.38, .3), (1.66, 1.42), (1.48, 1.40), (1.05, .30))])
    for f, _ in flaps:
        hull([q.co for q in f.bm.verts], f)


def mining_drone():
    """Works alone for a shift: holds on to the rock with three claws, drills, and carries what it cut back to the ship."""
    Asset("mining_drone", OUT, 4096, .65, .50, 47)
    hull_, dk, s = mat("paint", (.34, .35, .35), rough=.48, chip=5), mat("cast", DARK, rough=.52), steel()
    yl, iron = mat("paint", YELLOW, rough=.46, chip=5), mat("metal", (.26, .26, .27), rough=.30, tarnish=.4)
    foil = mat("metal", (.50, .36, .16), rough=.34, tarnish=.4)
    b = Part("Body", sharp=40)
    fr = FRONT                                                         # Z to the front, Y up
    o = lambda w, h, c: [(w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c), (-w + c, -h), (w - c, -h), (w, -h + c)]     # noqa: E731
    b.loft([[(x, y, z) for x, y in o(*q)] for z, q in ((-.62, (.30, .26, .10)), (-.56, (.36, .32, .12)), (-.10, (.38, .34, .12)), (.30, (.36, .32, .12)), (.52, (.26, .23, .09)), (.56, (.22, .19, .08)))], hull_, at=fr)
    for z in (-.34, .12):
        b.loft([[(x, y, zz) for x, y in o(*q)] for zz, q in ((z - .030, (.379, .339, .12)), (z - .024, (.392, .352, .125)), (z + .024, (.392, .352, .125)), (z + .030, (.379, .339, .12)))], dk, cap=False, at=fr)
    b.loft([[(x, y, zz) for x, y in o(*q)] for zz, q in ((-.27, (.3815, .3415, .12)), (-.265, (.385, .345, .122)), (-.20, (.385, .345, .122)), (-.195, (.3815, .3415, .12)))], yl, cap=False, at=fr)
    for sx in (-1, 1):                                                 # tanks
        b.lathe([(0, -.22), (.05, -.21), (.095, -.17), (.11, -.12), (.11, .12), (.095, .17), (.05, .21), (0, .22)], foil, T(sx * .49, .12, -.04) @ fr, 40)
        for y in (.02, .22):
            b.lathe([(.111, -.012), (.117, -.010), (.117, .010), (.111, .012)], dk, T(sx * .49, y, -.04) @ fr, 40, cap=False)
            b.box((.10, .030, .05), (sx * .40, y, -.04), dk, .006, 2)
        b.box((.006, .30, .16), (sx * .384, -.02, .10), dk, .003, 1)
        for k in range(7):
            b.box((.020, .012, .15), (sx * .392, -.14 + k * .04, .10), s, .003, 1)
    b.box((.30, .36, .060), (0, .08, .365), dk, .012, 3)               # electronics, and the mast
    b.cyl((.09, .18, .39), (.09, .18, .66), .012, s)
    b.cyl((.09, .18, .66), (.09, .18, .69), .030, dk)
    b.lathe([(.0, .0), (.07, .006), (.125, .030), (.13, .034), (.12, .034), (.065, .014), (0, .010)], hull_, T(-.07, .17, .48) @ R(-35, "X"), 48)
    b.cyl((-.07, .17, .39), (-.07, .17, .485), .016, s)
    # engines: one at the back, and small ones at the corners
    b.lathe([(0, .55), (.15, .55), (.17, .60), (.13, .66), (.12, .70), (.20, .86), (.205, .865), (.19, .865), (.10, .71), (0, .70)], [dk, dk, dk, iron, iron, iron, iron, dk, mat("light", (1, .32, .06), glow=2.5, label="Light_Engine")], R(-90, "X"), 64)
    n = 0
    for sx in (-1, 1):
        for sz in (-1, 1):
            for y in (-.28, .46):
                b.box((.10, .13, .10), (sx * .345, y, sz * .305), dk, .016, 3)
                for d in ((sx, 0, 0), (0, 0, sz)):
                    a = Vector((sx * .345, y, sz * .305))
                    b.lathe([(0, 0), (.014, 0), (.022, .034), (.020, .034), (.012, .006)], iron, along(a + Vector(d) * .048, a + Vector(d)), 24, cap=False)
                    n += 1
                    mark(f"Thruster_{n + 1:02d}", a + Vector(d) * .085, d, (0, 1, 0))
    mark("Thruster_01", (0, .87, 0), (0, 1, 0))
    # eyes and lamps
    b.box((.56, .060, .060), (0, -.415, .345), dk, .012, 3)             # a bar of lamps over the front
    for x in (-.20, .20):
        b.box((.030, .10, .050), (x, -.37, .315), dk, .006, 2)
    for k in range(6):
        b.box((.076, .006, .034), (-.215 + k * .086, -.4455, .345), mat("light", (1, .92, .80), glow=7, label="Light_Work"), .002, 1)
    b.box((.110, .070, .150), (-.135, -.560, .105), dk, .012, 3)        # measuring head, beside the drill
    for z, r in ((.145, .030), (.075, .018)):
        b.cyl((-.135, -.590, z), (-.135, -.606, z), r, s, seg=32)
        b.cyl((-.135, -.6055, z), (-.135, -.6075, z), r * .78, mat("glass", (.010, .016, .030), rough=.04, alpha=.95, label="Glass_Eye"), seg=32)
    b.tube(curve([(-.085, -.555, .060), (-.060, -.580, .030), (-.050, -.575, -.005), (-.060, -.540, -.030)], 5), .010, rubber(), 10)
    # drill
    b.cyl((0, -.50, -.06), (0, -.68, -.06), .115, dk, seg=48, bevel=.01)
    b.cyl((0, -.66, -.06), (0, -.72, -.06), .085, s, seg=48)
    bt = Part("Bit", at=(0, -.72, -.06), rot=(90, 0, 0), sharp=32)
    bt.lathe([(0, 0), (.062, 0), (.066, .006), (.066, .05), (.050, .06), (.050, .30), (.060, .31), (.090, .36), (.088, .385), (.060, .40), (0, .41)], [s, s, dk, dk, s, s, iron, iron, iron, iron], seg=56)
    for st in range(2):
        m = 64
        V = []
        for i in range(m + 1):
            a, z = TAU * 3.0 * i / m + st * math.pi, .065 + .235 * i / m
            V += [(.049 * math.cos(a), .049 * math.sin(a), z), (.078 * math.cos(a), .078 * math.sin(a), z + .002), (.078 * math.cos(a), .078 * math.sin(a), z + .010), (.049 * math.cos(a), .049 * math.sin(a), z + .012)]
        F = [(4 * i + j, 4 * i + (j + 1) % 4, 4 * i + 4 + (j + 1) % 4, 4 * i + 4 + j) for i in range(m) for j in range(4)] + [(3, 2, 1, 0), (4 * m, 4 * m + 1, 4 * m + 2, 4 * m + 3)]
        bt.faces(V, F, iron)
    for k in range(22):                                                # buttons of hard metal on the head
        q, a = .018 + .066 * math.sqrt((k + .5) / 22), k * 2.4
        z = .408 - .9 * max(0, q - .052) - .004
        bt.lathe([(.0085, 0), (.0080, .006), (.0045, .010), (0, .011)], s, T(q * math.cos(a), q * math.sin(a), z), 12)
    mark("Muzzle_01", (0, 0, .41), (0, 0, 1), (0, 1, 0), bt)
    claws = []
    for k, t in enumerate((90, 210, 330)):                             # three arms
        a = math.radians(t)
        c, sn = math.cos(a), math.sin(a)
        root = Vector((c * .33, -.30, sn * .29))
        b.box((.13, .15, .13), T(*root) @ Matrix.Rotation(-a, 4, "Y"), dk, .018, 3)
        arm = Part(f"Claw_{k + 1:02d}", at=root + Vector((c * .05, 0, sn * .05)), sharp=40)
        arm.m = Matrix.Rotation(-a, 4, "Y")                            # X outward, Y back
        arm.cyl((.02, 0, -.055), (.02, 0, .055), .040, s, seg=28)
        arm.prism([(0, .045), (-.045, 0), (-.030, -.30), (.030, -.34), (.080, -.30), (.065, 0)], .060, hull_, T(.06, -.01, -.030), .010, 2)
        arm.cyl((.100, -.315, -.050), (.100, -.315, .050), .036, s, seg=28)
        arm.prism([(.040, .02), (-.045, -.02), (-.055, -.25), (-.130, -.37), (-.090, -.37), (.010, -.27)], .046, dk, T(.100, -.315, -.023), .008, 2)
        for q in (-1, 1):
            arm.loft([[(x, y, q * .034 + w) for x, w in ((cx - r, -r), (cx + r, -r), (cx + r, r), (cx - r, r))] for y, cx, r in ((-.60, .030, .020), (-.68, -.010, .016), (-.745, -.055, .004))], iron)
        arm.cyl((.12, -.03, 0), (.145, -.24, 0), .016, s, seg=16)
        arm.cyl((.12, -.02, 0), (.133, -.14, 0), .026, dk, seg=20)
        arm.m = Matrix()
        claws.append((arm, [Quaternion(Matrix.Rotation(-a, 3, "Y") @ Z, math.radians(g)) for g in (0, -26)]))
    hp = Part("Hopper", at=(0, .30, -.345), sharp=40)                  # where the ore goes
    hp.loft([[(x, y, z) for x, y in rounded(.50 - q, .56 - q, .05, 4)] for z, q in ((.02, .0), (-.10, .0), (-.24, .10), (-.27, .14))], yl)
    for x in (-.17, 0, .17):
        hp.box((.030, .575, .09), (x, 0, -.05), dk, .006, 2)
    hp.box((.20, .24, .012), (0, 0, -.272), dk, .004, 2)
    decal(b, "num:14:pale", (-.379, .20, .11), -X, Z, .20, .07, .02, worn=.6)
    decal(hp, "sign:ore:ink", (0, .28, -.05), Y, Z, .09, .09, .02, worn=.5)
    for arm, q in claws:
        arm.ob.rotation_mode = "QUATERNION"
        clip("Open", arm, "rotation_quaternion", [(0, tuple(q[0])), (.9, tuple(q[1]))])
    turning("Work", [bt], 360 * 5, 2.0, 2, (90, 0, 0))
    for arm, _ in claws:
        hull([q.co for q in arm.bm.verts], arm)
    hull([q.co for q in bt.bm.verts], bt)
    hull([q.co for q in hp.bm.verts], hp)
    hull([q.co for q in b.bm.verts if abs(q.co.z) < .42 and abs(q.co.x) < .42])
    hull([q.co for q in b.bm.verts if abs(q.co.x) > .36 and abs(q.co.z + .04) < .13])


def survey_stake():
    """Driven into the ground to claim a place or to mark what a scan found. Origin at ground level: its point goes 0.38 m down."""
    Asset("survey_stake", OUT, 2048, .6, .5, 49)
    s, yl, dk = steel(rough=.36), mat("paint", YELLOW, rough=.44, chip=2), mat("cast", DARK, rough=.5)
    wh = mat("paint", (.55, .56, .56), rough=.42, chip=2)
    b = Part("Body", sharp=35)
    b.lathe([(0, -.38), (.0035, -.372), (.014, -.33), (.0165, -.31), (.0165, .02), (.0150, .04), (.0150, .78)], [s, s, s, s, s, wh], seg=32, cap=False)
    V, m = [], 90                                                      # the screw that holds it
    for i in range(m + 1):
        a, z, w = TAU * 3.2 * i / m, -.335 + .24 * i / m, .016 + .022 * min(1, i / 14)
        V += [(.0155 * math.cos(a), .0155 * math.sin(a), z), (w * math.cos(a), w * math.sin(a), z + .0015), (w * math.cos(a), w * math.sin(a), z + .0040), (.0155 * math.cos(a), .0155 * math.sin(a), z + .0055)]
    b.faces(V, [(4 * i + j, 4 * i + (j + 1) % 4, 4 * i + 4 + (j + 1) % 4, 4 * i + 4 + j) for i in range(m) for j in range(4)] + [(3, 2, 1, 0), (4 * m, 4 * m + 1, 4 * m + 2, 4 * m + 3)], s)
    b.lathe([(.016, .0), (.050, .0), (.056, .004), (.056, .009), (.030, .016), (.0165, .034)], dk, seg=48, cap=False)
    for z in (.30, .42, .54):                                          # bands that shine back at a lamp
        b.lathe([(.0151, z), (.0168, z + .002), (.0168, z + .058), (.0151, z + .060)], yl, seg=32, cap=False)
    b.cyl((-.105, 0, .80), (.105, 0, .80), .0125, dk, seg=24, bevel=.004)   # bar to turn it with
    for x in (-1, 1):
        for k in range(6):
            b.lathe([(.0125, -.002), (.0142, -.001), (.0142, .001), (.0125, .002)], rubber(), along((x * (.045 + k * .010), 0, .80), (x, 0, .80)), 24, cap=False)
    b.lathe([(.015, .76), (.024, .775), (.024, .825), (.036, .838), (.040, .845), (.040, .915), (.036, .922), (.020, .924)], [dk, dk, dk, wh, wh, wh, wh], seg=48, cap=False)
    b.box((.062, .006, .044), (0, -.041, .880), dk, .002, 2)
    b.box((.054, .0008, .036), (0, -.0442, .880), mat("metal", (.50, .50, .49), rough=.36), 0)
    decal(b, "num:0231:ink", (0, -.0446, .885), -Y, Z, .044, .016, .002, worn=.2)
    l = Part("Lamp", at=(0, 0, .924), sharp=40)
    l.lathe([(.022, .0), (.034, .002), (.034, .006), (.022, .008)], dk, seg=48)
    l.lathe([(.027, .007), (.029, .010), (.029, .040), (.027, .043)], mat("light", (1.0, .36, .04), glow=3.5, label="Light_Stake"), seg=48, cap=False)
    l.lathe([(0, .058), (.020, .056), (.033, .050), (.035, .046), (.035, .042), (.022, .041)], dk, seg=48, cap=False)
    for k in range(4):
        t = TAU * (k + .5) / 4
        l.cyl((.0315 * math.cos(t), .0315 * math.sin(t), .005), (.0315 * math.cos(t), .0315 * math.sin(t), .045), .0024, s, seg=10)
    l.cyl((0, 0, .057), (0, 0, .250), .0022, s, r2=.0012, seg=10)
    l.cyl((0, 0, .246), (0, 0, .254), .0035, dk)
    turning("Work", [l], 360, 3.0)
    grip("Grip_Main", (.065, 0, .80), (0, -1, 0), (-1, 0, 0))
    grip("Grip_Off", (-.065, 0, .80), (0, -1, 0), (1, 0, 0))
    mark("Interact_01", (0, -.05, .88), (0, -1, 0))
    b.box((.256, .0026, .126), (0, -.0260, .683), dk, .001, 2)          # a sheet for the tag of whoever claims the place, clamped to the staff
    for z in (.650, .716):
        b.lathe([(.0152, z - .009), (.0205, z - .008), (.0205, z + .008), (.0152, z + .009)], dk, seg=32, cap=False)
        b.box((.030, .012, .016), (0, -.0205, z), dk, .002, 2)
    mark("Tag_01", (0, -.0274, .670), (0, -1, 0))
    hull_all()


def make(n):
    global OUT
    OUT = os.path.join(HERE, "tools", n + ".glb")
    globals()[n]()
    kit.finish()


if __name__ == "__main__":
    kit.build([a for a in sys.argv if a in ALL] or ALL, make)
