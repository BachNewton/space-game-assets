"""What makes one kind of plant different from another: numbers only. grow.py, mesh.py, leaf.py and bark.py read them.

Lengths in meters, angles in degrees, years of growth in the bed.
"""

ELM = dict(
    name="elm",
    # --- growth (grow.py)
    years=15, internode=.042, longest=15,              # internode: between two leaves; longest: leaves on the strongest shoot of a year
    leaves="alternate",                                # alternate: left, right, in one plane; spiral: 137.5 degrees on; opposite: pairs, each crossed to the last
    branch_angle=60, angle_spread=9, zigzag=7,
    leader=.55, leader_young=.68,                                # above .5 the main shoot is favored over its side shoots, below .5 the side shoots; leader_young: of the stem, while it is trained
    feed=5, feed_young=5, least=4,        # shoots of a year for each lit bud; the second number counts for the first years; least: below it a bud stays asleep
    full=14500,                                        # leaves that a bed can feed when the plant is as old as years
    shade=.22, shade_fall=1.9, shade_deep=8,         # shade that one leaf throws, how fast it fades downward and how many cells deep
    side_light=.35, side_shade=.55,                     # the share of light that comes from the sides, and how fast leaves close by take it
    to_light=.16, to_up=.030, wander=.055,
    shed=.1, keep_dead=.10, bare=1,                      # a branch with less light than this for each of its shoots dies; the share of dead ones that still hang there; bare: years without leaves after which wood dies
    spur=.16, bare_low=17, bare_high=9,                # the chance that a sleeping bud on an old twig still makes leaves in good light; leaves for each meter of twig below which it is cut off, low and high in the crown
    ring=2.6e-7,                                       # wood that one leaf adds each year to every stem under it, in square meters
    # --- the gardener
    clear=1.75, clear_year=10, top=6.0, wide=2.35,      # nothing hangs below clear from clear_year on; top and wide: where shoots are cut back
    room=.24,                                          # between two limbs on one side of the stem; less on thinner ones
    # --- leaves (mesh.py, leaf.py)
    leaf_long=.092, leaf_wide=.475, leaf_angle=56, petiole=.07,
    veins=13, tooth=.055, leaf_color=(.082, .136, .038), young_color=(.150, .218, .055), back_color=(.130, .176, .082), through=(2.5, 2.1, .80),      # through: the color of light that came through a leaf, against the leaf's own
    # --- bark (bark.py): plates around the stem, how much longer than wide they are, depth in millimeters, colors of ridge and crack
    plates=15, plate_long=5.5, bark_deep=4.2, ridge=(.205, .178, .150), crack=(.060, .040, .028), twig=(.135, .088, .058),
)

# Kinds without wood (herb.py grows them, blade.py paints them).
# size, wide: a full blade in meters, and its width against its length. outline: how it swells from the foot and narrows to the tip. run: veins `along` the blade or `across` from a midrib
# stalk: length of the longest stalk, its radius at the foot. hold: degrees from upright of the newest and the oldest leaf where they leave the soil. bend: how much a leaf gives under its own weight, along
# the stalk and along the blade. hinge: degrees that the blade turns out where it leaves the stalk. crown: how far apart the leaves leave the soil
ASPIDISTRA = dict(
    name="aspidistra", form="clump", size=.50, wide=.185, outline=(.85, .80), point=.25, run="along", veins=9, relief=.00030, pale=.35, rough=.42,
    leaf_color=(.042, .098, .030), young_color=(.095, .185, .045), stalk_color=(.060, .115, .034), back=(1.35, 1.25, 1.35), through=(1.25, 1.35, .80), share=.25,
    stalk=.22, stalk_r=.0032, hold=(4, 17), bend=(.15, .75), hinge=4, cup=.50, ripple=.010, crown=(.062, .040), spread="row", rows=22, slack=1.1,
)
LILY = dict(
    name="lily", form="clump", size=.235, wide=.40, outline=(.62, .78), point=.45, run="across", veins=13, rise=.16, sweep=.10, relief=.00042, pale=.45, rough=.42,
    leaf_color=(.028, .082, .020), young_color=(.090, .190, .035), stalk_color=(.060, .125, .030), back=(1.35, 1.22, 1.30), through=(1.25, 1.35, .80), share=.28,
    stalk=.34, stalk_r=.0028, hold=(3, 36), bend=(.35, 1.3), hinge=24, cup=.34, ripple=.018, crown=(.040, .040), spread="round", rows=17, slack=3.2,
    own=dict(outline=(.60, .85), point=.55, veins=9, leaf_color=(.62, .62, .52), young_color=(.50, .55, .36), marble=None, relief=.00018, pale=.25, rough=.5),       # the white leaf behind its flowers
    own_stalk=(.55, .50, .26), own_bumps=True,
)
POTHOS = dict(
    name="pothos", form="vine", size=.125, wide=.80, outline=(.42, .78), point=.50, notch=.13, run="across", veins=10, rise=.20, sweep=.16, relief=.00040, pale=.35, rough=.43,
    leaf_color=(.060, .135, .024), young_color=(.160, .255, .050), stalk_color=(.085, .145, .035), back=(1.30, 1.18, 1.35), through=(1.30, 1.35, .70), share=.34, marble=(.300, .330, .090),
    stalk=.085, stalk_r=.0017, stem_r=.0030, internode=.052, bend=(.3, 1.3), cup=.30, ripple=.012, rows=12, slack=2.2,
)
KINDS = {"elm": ELM, "aspidistra": ASPIDISTRA, "lily": LILY, "pothos": POTHOS}

# A shape of a kind: its seed, its age and where its light comes from (x, y, z: toward the lamps). `set` changes single values of its kind for it alone
SHAPES = {
    "elm_a": dict(kind="elm", seed=4, light=(.30, -.16, 1.0)),
    "elm_b": dict(kind="elm", seed=31, light=(.08, .10, 1.0), years=12, set=dict(top=5.15, wide=1.9, clear=2.0, clear_year=9, full=11500)),     # for a room of 6 m
    "elm_c": dict(kind="elm", seed=45, light=(-.34, .20, 1.0), set=dict(top=5.6, wide=2.2, leader=.50)),
    "elm_young": dict(kind="elm", seed=7, light=(.10, -.10, 1.0), years=7, set=dict(top=3.7, wide=1.1, clear=1.15, clear_year=6, full=3600, room=.16)),
    # leaves: how many; scale: of the whole plant; light: where they turn to; wall: how far behind the stem there is a wall (+y); pot: how far the soil reaches round it, else it reaches to the sides and
    # .20 m to the front. What grows beyond the soil hangs down
    "aspidistra_a": dict(kind="aspidistra", seed=3, light=(.1, -.8, 1.0), leaves=34, scale=1.0, wall=.17),
    "aspidistra_b": dict(kind="aspidistra", seed=8, light=(-.3, -.7, 1.0), leaves=25, scale=.86, wall=.17),
    "aspidistra_small": dict(kind="aspidistra", seed=5, light=(.2, -.6, 1.0), leaves=13, scale=.58, wall=.10, pot=.085),
    "lily_a": dict(kind="lily", seed=4, light=(.2, -.7, 1.0), leaves=44, scale=.88, flowers=3, wall=.17),
    "lily_b": dict(kind="lily", seed=9, light=(-.2, -.6, 1.0), leaves=30, scale=.70, flowers=1, wall=.11),
    "lily_small": dict(kind="lily", seed=12, light=(0, -.5, 1.0), leaves=22, scale=.52, flowers=1, wall=.13, pot=.085),
    # wire: where the wire stands that it climbs (x, y) and how high it has come; free: limits to the left and right
    "pothos_a": dict(kind="pothos", seed=5, light=(.3, -1.0, .8), stems=((1.17, 0), (.86, 0), (.40, .9), (.30, -.3)), wire=(.07, .136), free=(-.045, .45)),
    "pothos_b": dict(kind="pothos", seed=14, light=(-.2, -1.0, .8), stems=((1.08, 0), (.70, 0), (.34, 1.0), (.42, -1.1)), wire=(.03, .126), free=(-.35, .35)),
    "pothos_hang": dict(kind="pothos", seed=21, light=(0, -1.0, .6), stems=((-.62, -.5), (-.44, .1), (-.30, .7), (-.50, 1.0), (-.20, -1.2)), wire=None, free=(-.3, .3)),
}
STATES = ("fresh", "thirsty", "dead")


def of(shape):
    """All values of a shape."""
    q = SHAPES[shape]
    return dict(KINDS[q["kind"]], **q.get("set", {}))
