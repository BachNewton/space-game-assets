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
# the stalk and along the blade. hinge: degrees that the blade turns out where it leaves the stalk. crown: how far apart the leaves leave the soil, heart: how high above it the newest does
ASPIDISTRA = dict(
    name="aspidistra", form="clump", size=.50, wide=.185, outline=(.85, .80), point=.25, run="along", veins=9, relief=.00030, pale=.35, rough=.42,
    leaf_color=(.068, .142, .046), young_color=(.120, .225, .060), stalk_color=(.075, .140, .042), back=(1.30, 1.20, 1.30), through=(1.30, 1.35, .80), share=.36,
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
# Kinds with flowers (flower.py grows them, petal.py paints their petals). cells: what the sheet of pictures holds: 0 leaf, 1 old leaf, 2 dead leaf, 3 another leaf, 4 to 6 petals: fresh, old, dead
# florets: how many tiny flowers in the middle of a daisy, disc: its radius
# petal: size and wide as of a blade; strips: so many narrow ones in one cell, notches: how deep at their end; color, edge_color (how much: edge), flame along the middle (how much: flames), foot up to foot_to; faded and dry_color: as it ages. flower: a whole small flower in one picture;
# lobe: half the width of its five lobes, upper: size of the upper two, heart: its middle, out to heart_to
BLOOM = [dict(age=.45), dict(age=.85, tip=1, yellow=1, spots=.1), dict(dead=1, torn=2), dict(age=.10)]
TULIP = dict(
    name="tulip", form="tulips", px=(256, 512), cells=BLOOM + [dict(paint="petal"), dict(paint="petal", old=1), dict(paint="petal", dead=1)], paint_seed=700,
    size=.21, wide=.20, outline=(.45, .95), point=.15, run="along", veins=11, relief=.00016, pale=.10, rough=.52,
    leaf_color=(.105, .175, .098), young_color=(.135, .215, .100), stalk_color=(.125, .205, .085), back=(1.08, 1.06, 1.10), through=(1.9, 1.5, 1.1), share=.58,
    stalk_r=.0036, cup=.75, ripple=.016, rows=14, slack=1.4, own_stalk=(.045, .028, .040),
    petal=dict(size=.062, wide=.66, outline=(.80, .46), point=.10, veins=9, color=(.52, .052, .028), edge_color=(.68, .17, .060), edge=.55, flame=(.40, .035, .040), flames=.55, foot=(.56, .42, .06), foot_to=.20,
               faded=(.62, .30, .16), dry_color=(.26, .125, .055), relief=.00010, rough=.46),
)
VIOLET = dict(
    name="violet", form="violet", px=(256, 512), cells=BLOOM + [dict(paint="corolla"), dict(paint="corolla"), dict(paint="corolla", dead=1)], paint_seed=800,
    size=.050, wide=.80, outline=(.50, .55), point=.05, run="across", veins=7, rise=.26, sweep=.10, relief=.00030, pale=.35, rough=.74,
    leaf_color=(.050, .105, .036), young_color=(.100, .180, .055), stalk_color=(.130, .120, .060), back=(1.35, 1.15, 1.40), through=(2.2, 1.7, 2.0), share=.58,
    stalk=.050, stalk_r=.0017, hold=(18, 80), bend=(.06, .30), hinge=10, cup=.30, ripple=.022, crown=(.014, .014), heart=.022, spread="round", rows=7, slack=2.6, own_stalk=(.62, .42, .04),
    flower=dict(across=.030, lobe=.46, upper=.84, blunt=2.6, color=(.120, .045, .330), edge_color=(.190, .090, .430), edge=.6, heart=(.085, .020, .200), heart_to=.24, throat=(.30, .26, .12), faded=(.25, .16, .30),
                dry_color=(.150, .095, .060), relief=.00012, rough=.58),
)
DAISY = dict(
    name="daisy", form="daisy", px=(256, 512), cells=BLOOM[:3] + [dict(paint="florets"), dict(paint="petal"), dict(paint="petal", old=1), dict(paint="petal", dead=1)], paint_seed=900,
    size=.085, wide=.27, outline=(1.25, .50), point=.05, run="across", veins=6, rise=.34, sweep=.05, relief=.00028, pale=.28, rough=.55,
    leaf_color=(.045, .105, .026), young_color=(.085, .170, .040), stalk_color=(.075, .135, .040), back=(1.15, 1.08, 1.12), through=(1.9, 1.9, 1.7), share=.60,
    stalk=.030, stalk_r=.0012, hold=(20, 72), bend=(.3, .8), hinge=8, cup=.30, ripple=.012, crown=(.018, .018), heart=.022, spread="round", rows=7, slack=2.2, florets=230, disc=.0064, disc_color=(.60, .33, .012), disc_green=(.36, .33, .030),
    petal=dict(size=.0215, wide=.53, strips=2, notches=.015, veins=4, color=(.66, .65, .60), edge_color=(.70, .69, .65), edge=.3, flame=(.62, .61, .55), flames=.0, foot=(.52, .54, .30), foot_to=.14,
               faded=(.56, .48, .33), dry_color=(.30, .20, .10), relief=.00006, rough=.60),
)
PERIWINKLE = dict(
    name="periwinkle", form="cover", px=(256, 512), cells=[dict(age=.5), dict(age=.85, tip=1, spots=.3), dict(paint="sprig", dead=1, pairs=6), dict(paint="sprig", pairs=7), dict(paint="corolla"), dict(age=.05), dict(paint="sprig", pairs=6)], paint_seed=1000,
    size=.040, wide=.56, outline=(.58, .66), point=.15, run="across", veins=7, rise=.22, sweep=.12, relief=.00011, pale=.38, rough=.50,
    leaf_color=(.026, .078, .024), young_color=(.085, .175, .040), stalk_color=(.070, .110, .035), back=(1.45, 1.30, 1.35), through=(1.20, 1.30, .85), share=.26, sprig=.15, dry_color=(.150, .100, .050),
    stalk_r=.0011, cup=.35, ripple=.010, rows=3, slack=2., own_stalk=(.40, .38, .25),
    flower=dict(across=.032, lobe=.40, upper=1., blunt=7., skew=.22, color=(.145, .125, .470), edge_color=(.20, .18, .54), edge=.4, heart=(.50, .50, .62), heart_to=.30, star=.10, throat=(.10, .09, .14), faded=(.26, .24, .40),
                dry_color=(.150, .095, .060), relief=.00010, rough=.55),
)
KINDS = {"elm": ELM, "aspidistra": ASPIDISTRA, "lily": LILY, "pothos": POTHOS, "tulip": TULIP, "violet": VIOLET, "daisy": DAISY, "periwinkle": PERIWINKLE}

# A shape of a kind: its seed, its age and where its light comes from (x, y, z: toward the lamps). `set` changes single values of its kind for it alone
SHAPES = {
    "elm_a": dict(kind="elm", seed=4, light=(.30, -.16, 1.0)),
    "elm_b": dict(kind="elm", seed=31, light=(.08, .10, 1.0), years=12, set=dict(top=5.15, wide=1.9, clear=2.0, clear_year=9, full=11500)),     # for a room of 6 m
    "elm_c": dict(kind="elm", seed=65, light=(-.2, .15, 1.0), years=20, set=dict(top=4.9, wide=4.6, leader=.5, clear=1.75, full=10500, room=.28, longest=20, to_up=.010)),     # broad and low: people sit under it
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
    # cut flowers stand in their vase: neck is how high its mouth is, mouth how wide; stems, how many, long, how far they stand above it; buds: which are still closed; fallen: petals on the table, days later
    "tulip_a": dict(kind="tulip", seed=3, light=(.25, -.6, 1.0), stems=7, neck=.200, mouth=.030, long=.235, buds=(3,), fallen=9),
    "tulip_b": dict(kind="tulip", seed=11, light=(-.3, -.6, 1.0), stems=5, neck=.200, mouth=.030, long=.215, buds=(0, 2, 3), fallen=5),
    "violet_a": dict(kind="violet", seed=6, light=(.15, -.6, 1.0), leaves=26, flowers=13, scale=.90, pot=.052),
    "violet_b": dict(kind="violet", seed=13, light=(-.2, -.5, 1.0), leaves=19, flowers=6, scale=.78, pot=.052),
    "daisy_a": dict(kind="daisy", seed=4, light=(.1, -.3, 1.0), leaves=34, flowers=9, scale=1.0, high=.26),
    "daisy_b": dict(kind="daisy", seed=15, light=(-.1, -.3, 1.0), leaves=22, flowers=4, scale=.85, high=.20),
    "daisy_cut": dict(kind="daisy", seed=8, light=(.1, -.5, 1.0), flowers=1, high=.118, cut=.030),     # one in a closed glass
    # reach: how far it has crept from its middle; litter: dry leaves of trees under it
    "periwinkle_a": dict(kind="periwinkle", seed=2, light=(0, 0, 1.0), sprigs=50, shoots=12, flowers=3, litter=7, reach=.27),
    "periwinkle_b": dict(kind="periwinkle", seed=5, light=(0, 0, 1.0), sprigs=52, shoots=13, flowers=1, litter=5, reach=.28),
    "periwinkle_c": dict(kind="periwinkle", seed=9, light=(0, 0, 1.0), sprigs=26, shoots=7, flowers=2, litter=4, reach=.19),
}
STATES = ("fresh", "thirsty", "dead")


def of(shape):
    """All values of a shape."""
    q = SHAPES[shape]
    return dict(KINDS[q["kind"]], **q.get("set", {}))
