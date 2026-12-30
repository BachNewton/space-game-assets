"""Highbalance's three landmarks, in the Ledger Houses' eight-sided, tiered forms."""
import math

T8 = math.pi / 8


def tier(g, rows, **k):
    g.lathe(rows, 8, soft=False, turn=T8, **k)


def spokes(n, r0, r1, z0, z1):
    return [[(math.cos(a) * r0, math.sin(a) * r0, z0), (math.cos(a) * r1, math.sin(a) * r1, z1)] for a in (2 * math.pi * i / n for i in range(n))]


def the_balance(api, lm):
    g = api.Geo(1)
    tier(g, [(330, 0), (330, 10), (318, 14)], wall="stone_a", cap="paved")
    for i in range(8):                               # terraces of the public market round the foot
        a = math.pi / 4 * i
        g.box(120, 46, 26, math.cos(a) * 235, math.sin(a) * 235, 14, a + math.pi / 2, wall="wall_a", cap="roof_a")
        g.box(96, 30, 14, math.cos(a) * 235, math.sin(a) * 235, 40, a + math.pi / 2, wall="wall_b", cap="green")
    tier(g, [(110, 14), (96, 40), (58, 70), (52, 330), (78, 372), (168, 402)], wall="wall_b", cap="roof_a")
    tier(g, [(172, 402), (178, 408), (178, 414)], wall="accent", cap="accent")
    tier(g, [(170, 414), (170, 452)], wall="glass", cap="roof_a")
    tier(g, [(180, 452), (180, 460), (150, 474), (90, 492), (40, 500)], wall="roof_a", cap="roof_b")
    tier(g, [(26, 500), (24, 524), (30, 528), (6, 540)], wall="glow", cap="accent")
    g.lathe([(4, 540), (.1, 600)], 6, wall="metal", cap=None)
    for line in spokes(8, 54, 170, 318, 408):
        g.beam(line, 10, 12, "accent", "accent")
    for s in (-1, 1):                                # two equal courts hang from the hall: the pans of the scale
        c = s * 250
        g.beam([(s * 150, 0, 440), (s * 265, 0, 440)], 26, 22, "accent", "accent")
        g.lathe([(30, 150), (52, 166), (52, 214), (40, 226)], 8, c, 0, wall="wall_a", cap="green", soft=False, turn=T8)
        g.lathe([(54, 184), (54, 192)], 8, c, 0, wall="glow", cap=None, soft=False, turn=T8)
        for i in range(4):
            a = math.pi / 2 * i + math.pi / 4
            g.beam([(c + math.cos(a) * 44, math.sin(a) * 44, 222), (c, 0, 438)], 5, 5, "bronze", "bronze")
    api.add("exchange", g)


def first_vault(api, lm):
    g = api.Geo(2)
    tier(g, [(255, 0), (255, 9), (246, 12)], wall="stone_b", cap="paved")
    for z, r in ((12, 92), (62, 122), (112, 152), (162, 178)):
        tier(g, [(r * .72, z), (r, z + 8), (r, z + 38), (r * .9, z + 46)], wall="wall_b", cap="roof_a")
        tier(g, [(r + 2.5, z + 20), (r + 2.5, z + 25)], wall="glow", cap=None)
        for line in spokes(8, r * 1.08, r * 1.08, z + 9, z + 37):
            x, y = line[0][0], line[0][1]
            g.box(9, 9, 30, x * .985, y * .985, z + 8, math.atan2(y, x), wall="accent", cap="accent")
    tier(g, [(120, 208), (60, 220), (20, 224)], wall="roof_a", cap="roof_b")
    for i in range(8):
        a = math.pi / 4 * i
        g.box(54, 40, 18, math.cos(a) * 212, math.sin(a) * 212, 12, a, wall="wall_a", cap="roof_c")
    api.add("tiers", g)


def harbor_rate(api, lm):
    g = api.Geo(3)
    tier(g, [(108, 0), (108, 10), (100, 13)], wall="stone_a", cap="paved")
    tier(g, [(48, 13), (30, 40), (19, 240), (34, 262), (34, 288), (22, 298), (5, 306)], wall="wall_a", cap="roof_a")
    for i, z in enumerate((90, 128, 166, 204)):
        r = 44 - i * 3
        g.lathe([(r - 9, z), (r, z + 2), (r, z + 9), (r - 9, z + 11)], 16, wall="glow", cap=None, soft=False)
        for line in spokes(4, 17, r - 6, z + 6, z + 6):
            g.beam(line, 4, 4, "bronze", "bronze")
    tier(g, [(35, 268), (35, 280)], wall="glow", cap=None)
    g.lathe([(3, 306), (.1, 345)], 6, wall="metal", cap=None)
    api.add("tower", g)
