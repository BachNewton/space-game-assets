"""The face of each species, from section 17 of the universe guide."""
R = lambda path, width, height, **k: dict(path=path, width=width, height=height, **k)
SPECIES = dict(
    human=dict(head=dict(hair=dict(thick=.012, front=40)), skin=(.47, .25, .14), hair=(.035, .02, .014)),
    marowen=dict(head=dict(width=.079, height=.108, eyes=dict(az=30, el=1), ears=dict(long=.02, wide=.012, out=6), nose=dict(size=.013),
                 signs=[R([(0, 6), (0, 45), (0, 88), (180, 50), (180, 10)], 10, .011, mirror=False),
                        dict(kind="beads", mat="hair", spine=1, xs=(0,), count=17, size=.0105, mirror=False),
                        dict(kind="beads", mat="hair", spine=1, xs=(.0165,), count=15, size=.0085)]), skin=(.55, .22, .08), hair=(.10, .035, .018)),
    oshene=dict(head=dict(width=.072, height=.150, depth=.1, jaw=.6, square=2.15, neck=.036, neck_len=.09, ears=None, brows=None, nose=dict(size=.008, wide=8, up=8, el=-13), mouth=dict(el=-28, wide=8, smile=.8, lips=.0015),
                eyes=dict(az=27, el=-1, w=.0125, h=.019, iris=.99),
                signs=[dict(kind="dots", mat="dark", path=[(93, -3)], size=.0045, tall=.3), *[dict(kind="ring", mat="gold", z=z, size=.0016, mirror=False) for z in (.166, .173, .180, .187)]]), skin=(.50, .44, .68), hair=(.3, .25, .45)),
    selvane=dict(head=dict(width=.071, height=.118, jaw=.5, square=2.2, neck=.042, nose=dict(size=.014, wide=8), mouth=dict(wide=11, smile=.4), eyes=dict(az=26, w=.0125, h=.013, slant=-8, open_up=34),
                 brows=dict(wide=34, tilt=7, arch=.8, thick=1.4, el=20), ears=dict(kind="long", long=.036, wide=.016, lean=105, out=14), hair=dict(front=46, thick=.009, nape=-44), signs=[dict(kind="patch", mat="dark2", area=(6, 46, -9, 14), n=2.5, mirror=False)]), skin=(.40, .37, .58), hair=(.80, .79, .82)),
    brannoc=dict(head=dict(width=.092, height=.108, depth=.1, jaw=1.0, square=3.0, neck=.075, nose=dict(size=.017, wide=16, el=-12), mouth=dict(wide=16, smile=.2, el=-36), eyes=dict(az=23, el=0, w=.0105, h=.0115, out=.35),
                 brows=None, ears=dict(long=.021, wide=.015, out=8), hair=dict(front=50, temple=44, thick=.006),
                 signs=[dict(kind="patch", mat="skin1", area=(-56, 56, 9.5, 23), high=.0115, bow=-3, n=10, mirror=False), dict(kind="patch", mat="skin1", area=(-43, 43, 22, 33), high=.0055, bow=-2, n=10, mirror=False), *[dict(kind="band", mat="mark", path=[(x, -52), (x, -58)], size=.0016, flat=.6) for x in (3.5, 10.5)]]),
                 skin=(.50, .10, .05), hair=(.03, .022, .02)),
    pellin=dict(head=dict(width=.094, height=.098, depth=.1, jaw=.86, square=2.2, neck=.046, nose=dict(size=.012, wide=11, up=9, down=8), mouth=dict(wide=17, smile=3.2), eyes=dict(az=27, w=.0155, h=.021, el=3), brows=dict(el=29, thick=2.4, wide=12),
                ears=dict(long=.034, wide=.031, out=48, lean=0), hair=dict(front=48, thick=.012, lumps=1.1, lump_size=30),
                signs=[dict(kind="dots", mat="freckle", path=p, size=s, tall=.55) for p, s in (([(33, -17), (47, -14), (40, -24)], .0032), ([(40, -13), (28, -22), (49, -21), (9, -6)], .0023))]), skin=(.40, .13, .08), hair=(.78, .68, .50)),
    ombrey=dict(head=dict(width=.066, height=.138, depth=.098, jaw=.92, crown=1.0, square=4.2, neck=.046, nose=dict(size=.018, wide=7.5, up=26, el=-12), mouth=dict(el=-34, wide=11, smile=.8), eyes=dict(az=24, open_up=14, h=.015, el=1),
                ears=dict(long=.016, wide=.011, out=6), hair=dict(front=50, temple=48, thick=.010, side=8), brows=dict(el=17, arch=.5),
                signs=[dict(kind="band", mat="gold", path=[(20, 17.5), (29, 17.5)], size=.0022, mirror=False, **{"raise": 1.7})]), skin=(.42, .13, .15), hair=(.80, .76, .68)),
    hallin=dict(head=dict(width=.084, height=.108, jaw=.88, square=2.4, neck=.06, nose=dict(size=.015, wide=17, up=10, down=7), mouth=dict(wide=13, el=-34), eyes=dict(az=22, el=0, w=.0115, h=.014, out=.3), brows=dict(el=15, thick=3.0, arch=0, wide=14, lift=.005), ears=None,
                hair=dict(kind="fur", face=39, mid=-10, tall=.12, thick=.02)), skin=(.12, .05, .025), hair=(.80, .74, .63)),
    stelk=dict(head=dict(width=.078, height=.116, jaw=.95, square=3.0, nose=dict(size=.014, wide=7.5, up=20), mouth=dict(wide=13, smile=-.4, lips=.0008, el=-36), eyes=dict(az=24, w=.0125, h=.0125, open_up=22, open_down=34, el=2), ears=dict(long=.022, wide=.013, out=5), hair=dict(front=46, temple=42, thick=.009), brows=dict(arch=0, thick=1.6, el=19, tilt=2),
               signs=[dict(kind="patch", mat="skin1", area=(42, 83, -19, -5), high=.0055, skew=3, wedge=.7, n=9), dict(kind="patch", mat="skin1", area=(26, 80, -49, -33), high=.0065, skew=12, wedge=.75, n=9)]), skin=(.56, .60, .57), hair=(.10, .115, .12)),
    amarit=dict(head=dict(width=.074, height=.116, jaw=.52, square=2.2, neck=.043, nose=dict(size=.016, wide=8.5), mouth=dict(wide=11, lips=.0036), ears=dict(kind="lobed", long=.026, wide=.016, out=12), hair=dict(front=50, temple=40, thick=.009, bun=.03), brows=dict(el=21, inner=16),
                signs=[dict(kind="band", mat="skin1", path=[(0, 11), (0, 42)], size=.0052, taper=.6, mirror=False, **{"raise": .2}), dict(kind="band", mat="skin1", path=[(5, 12), (15, 39)], size=.0048, taper=.6, **{"raise": .2}), dict(kind="patch", mat="dark2", area=(-62, 62, -5, 9), n=8, mirror=False)]), skin=(.60, .33, .15), hair=(.02, .02, .035), band=(.30, .13, .07)),
    lorune=dict(head=dict(width=.066, height=.126, jaw=.6, square=2.2, neck=.038, nose=dict(size=.013, wide=6.5, up=20), mouth=dict(wide=9.5, el=-34), eyes=dict(az=27, w=.0135, h=.019, iris=.6), brows=dict(thick=1.2, el=24), ears=dict(long=.02, wide=.013, out=8, el=-10), hair=dict(front=54, temple=46, thick=.007, long=.16, side=14),
                signs=[dict(kind="horn", mat="horn", path=[(20, 40), (38, 62), (110, 68), (138, 42), (142, 16)], size=.0125, round=.2, **{"raise": .9}), *[dict(kind="band", mat="dark2", path=[(48 + i * 5, 26 - i * 4), (48 + i * 5, 21 - i * 4)], size=.0009) for i in range(5)]]), skin=(.74, .68, .60), hair=(.72, .71, .74)),
    kesh=dict(head=dict(width=.082, height=.108, depth=.106, jaw=.86, square=2.7, neck=.066, nose=dict(size=.006, wide=13, up=9), mouth=dict(wide=16, smile=-.6, lips=.001), eyes=dict(az=27, w=.012, h=.012, out=.3, open_up=30, iris=.6), brows=None, ears=None,
              signs=[R([(27, 14), (40, 6), (36, -9), (22, -10), (13, 0), (16, 11), (27, 14)], 3.0, .0045), *[{"path": [[94.9, -17.6], [96.8, -24.4]], "width": 7.6, "height": 0.0022, "edge": 0.8}, {"path": [[91.7, -21.4], [94.3, -31.6]], "width": 11.3, "height": 0.0022, "edge": 0.8}, {"path": [[88.6, -24.8], [91.6, -38.1]], "width": 14.7, "height": 0.0022, "edge": 0.8}, {"kind": "band", "mat": "skin2", "path": [[93.5, -15.7], [90.8, -18.1], [88.5, -20.3], [86.9, -22.2], [85.8, -23.9], [85.3, -25.3], [85.4, -26.5], [86.1, -27.4], [87.4, -28.2], [89.2, -28.7], [91.5, -29.1], [94.2, -29.4], [97.3, -29.5], [100.6, -29.5]], "size": 0.0021, "flat": 0.55, "raise": 0.12, "taper": 0.75, "round": 0.3}, {"kind": "band", "mat": "skin2", "path": [[89.6, -18.6], [85.2, -22.2], [81.6, -25.4], [78.7, -28.3], [76.7, -30.8], [75.6, -32.9], [75.6, -34.7], [76.5, -36.1], [78.4, -37.3], [81.3, -38.1], [85.1, -38.7], [89.6, -39.0], [94.7, -39.2], [100.3, -39.2]], "size": 0.0021, "flat": 0.55, "raise": 0.12, "taper": 0.75, "round": 0.3}, {"kind": "band", "mat": "skin2", "path": [[85.9, -21.1], [80.0, -25.8], [74.8, -30.0], [70.4, -33.7], [67.2, -37.0], [65.1, -39.7], [64.5, -42.0], [65.4, -43.9], [67.9, -45.3], [71.9, -46.4], [77.3, -47.2], [84.0, -47.6], [91.6, -47.8], [99.9, -47.9]], "size": 0.0021, "flat": 0.55, "raise": 0.12, "taper": 0.75, "round": 0.3}, {"kind": "band", "mat": "skin2", "path": [[14, -13], [22, -16.5], [32, -15]], "size": 0.0008, "flat": 0.35, "raise": 0.1, "mirror": True}],
                     dict(kind="dots", mat="dark", path=[(3, -17)], size=.002, tall=.3)]), skin=(.30, .33, .24), hair=(.2, .2, .15)),
)

# Skin tones, from section 18 of the guide: name -> (skin, usual hair), linear color. The first is the species' default.
TONES = dict(
    human=dict(tan=((.47, .25, .14), (.035, .02, .014)), fair=((.68, .39, .27), (.20, .10, .04)), rose=((.66, .37, .27), (.09, .04, .02)), olive=((.50, .31, .17), (.02, .015, .012)),
               brown=((.24, .115, .06), (.012, .009, .008)), deep=((.085, .04, .024), (.008, .007, .007)), silver_elder=((.60, .36, .25), (.55, .54, .52))),
    likewise=dict(tan=((.47, .25, .14), (.035, .02, .014)), fair=((.70, .47, .36), (.28, .16, .07)), brown=((.24, .115, .06), (.02, .014, .012)), deep=((.095, .046, .028), (.42, .41, .40))),
    marowen=dict(amber=((.55, .22, .08), (.10, .035, .018)), clay=((.42, .13, .055), (.05, .02, .012)), umber=((.20, .075, .03), (.025, .012, .008)), sand=((.66, .36, .17), (.16, .07, .03))),
    pellin=dict(brick=((.40, .13, .08), (.78, .68, .50)), peach=((.68, .32, .20), (.55, .26, .10)), cocoa=((.17, .065, .04), (.80, .72, .58)), plum=((.27, .085, .11), (.70, .60, .50))),
    hallin=dict(dark=((.12, .05, .025), (.80, .74, .63)), slate=((.195, .15, .125), (.75, .75, .74)), russet=((.26, .10, .05), (.42, .22, .10)), pale=((.52, .38, .32), (.30, .27, .25))),
    amarit=dict(gold=((.60, .33, .15), (.02, .02, .035)), bronze=((.36, .17, .07), (.015, .013, .02)), night=((.13, .06, .035), (.012, .012, .02)), pearl=((.74, .53, .37), (.06, .035, .05))),
    brannoc=dict(red=((.50, .10, .05), (.03, .022, .02)), rust=((.40, .15, .055), (.05, .025, .015)), iron=((.16, .06, .05), (.02, .017, .016)), ochre=((.56, .27, .08), (.09, .04, .02))),
    selvane=dict(violet=((.40, .37, .58), (.80, .79, .82)), dusk=((.16, .15, .29), (.62, .63, .70)), teal=((.22, .38, .42), (.74, .80, .80)), ash=((.46, .44, .47), (.12, .11, .15))),
    # one color, only lighter and darker
    oshene=dict(mid=((.35, .28, .55), (.3, .25, .45)), light=((.46, .39, .65), (.3, .25, .45)), dark=((.23, .17, .41), (.3, .25, .45))),
    ombrey=dict(mid=((.42, .13, .15), (.80, .76, .68)), light=((.55, .22, .23), (.86, .83, .77)), dark=((.27, .07, .09), (.60, .55, .48))),
    stelk=dict(mid=((.33, .40, .35), (.055, .065, .07)), light=((.45, .52, .47), (.12, .135, .14)), dark=((.21, .265, .23), (.03, .034, .038))),
    lorune=dict(mid=((.52, .40, .28), (.72, .71, .74)), light=((.65, .53, .40), (.82, .81, .83)), dark=((.37, .27, .185), (.52, .51, .55))),
    kesh=dict(issue=((.30, .33, .24), (.2, .2, .15))),
)
SPECIES["likewise"] = dict(head=dict(hair=dict(thick=.010, front=42), nose=dict(size=.0145, wide=9.5), brows=dict(arch=1.4, thick=1.6),
                                     signs=[dict(kind="band", mat="seam", path=[(58, 40), (62, 10), (56, -18), (38, -44), (20, -62)], size=.0007, **{"raise": .1})]), skin=(.47, .25, .14), hair=(.035, .02, .014))


def dressed(name, tone=None, hair=None):
    """A copy of a species' spec in one of its skin tones, with another hair color if you like."""
    s = dict(SPECIES[name])
    t = TONES[name][tone or next(iter(TONES[name]))]
    s["skin"], s["hair"] = t[0], hair or t[1]
    if name == "amarit":
        s["band"] = tuple(c * .45 for c in t[0])
    return s
