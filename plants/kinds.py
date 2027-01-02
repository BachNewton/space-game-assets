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
FERN = dict(
    name="fern", solid=(7,), form="fern", px=(256, 512), cells=[dict(paint="pinna"), dict(paint="pinna", old=.45), dict(paint="pinna", dead=1), dict(paint="pinna", young=1), dict(paint="pinna"), dict(paint="pinna", old=.95), dict(paint="pinna", dead=1)], paint_seed=1100,
    size=.125, wide=.32, leaflets=17, relief=.00035, pale=.40, rough=.58,                   # a feather of its fronds
    leaf_color=(.042, .100, .020), young_color=(.105, .190, .040), stalk_color=(.110, .130, .045), dry_color=(.150, .088, .040), own_stalk=(.115, .062, .030), back=(1.25, 1.12, 1.25), through=(3.0, 2.7, 1.6), share=.46,
    frond=.62, stalk=.20, pairs=21, stalk_r=.0021, hold=(12, 62), give=1.05, slack=1.1,      # frond: length of the longest; stalk: the share of it without feathers
)
# What people eat (the greenhouses of the Open Door, garden beds, pots in a cabin). bed: nothing holds them in at the front; lod: rows of triangles along a leaf in the lighter version
LETTUCE = dict(
    name="lettuce", solid=(7,), form="clump", bed=True, px=(256, 512), size=.155, wide=.92, outline=(.72, .34), point=.0, run="across", veins=7, rise=.34, sweep=.10, relief=.00075, pale=.55, rough=.50, paint_seed=1300, frill=.07, mid_wide=2.6,
    leaf_color=(.105, .215, .030), young_color=(.230, .340, .070), stalk_color=(.34, .42, .17), back=(1.15, 1.08, 1.25), through=(1.9, 1.6, 1.0), share=.48,
    stalk=.012, stalk_r=.0040, hold=(6, 76), bend=(.05, .75), hinge=4, cup=.62, ripple=.075, waves=4.3, crown=(.012, .012), heart=.022, spread="round", rows=9, slack=1.3, lod=2,
)
CHARD = dict(
    name="chard", solid=(7,), form="clump", bed=True, px=(256, 512), size=.27, wide=.58, outline=(.48, .55), point=.05, run="across", veins=9, rise=.26, sweep=.12, relief=.00110, pale=.30, rough=.40, paint_seed=1400, frill=.05, mid_wide=1.9,
    leaf_color=(.034, .098, .022), young_color=(.085, .170, .035), stalk_color=(.40, .030, .050), mid_color=(.42, .040, .055), back=(1.30, 1.15, 1.25), through=(3.2, 3.0, 1.6), share=.42,
    stalk=.17, stalk_r=.0058, hold=(4, 42), bend=(.12, 1.0), hinge=10, cup=.40, ripple=.032, waves=3.3, crown=(.018, .018), heart=.015, spread="round", rows=10, slack=1.9, lod=3,
)
BASIL = dict(
    name="basil", solid=(7,), form="bush", px=(256, 512), cells=BLOOM + [dict(age=.5), dict(age=.9, yellow=1, spots=.4), dict(dead=1)], paint_seed=1500, size=.072, wide=.60, outline=(.55, .78), point=.25, run="across", veins=6, rise=.24, sweep=.14, relief=.00085, pale=.35, rough=.42,
    leaf_color=(.050, .140, .022), young_color=(.115, .235, .040), stalk_color=(.100, .165, .050), back=(1.30, 1.15, 1.30), through=(2.8, 2.6, 1.4), share=.46,
    stalk=.01, stalk_r=.0026, bend=(.1, .75), cup=.42, ripple=.016, rows=4, slack=2.2, lod=1,
)
TOMATO = dict(
    name="tomato", solid=(4, 6, 7), own_stalk=(.235, .170, .095), form="tomato", px=(512, 1024), cells=[dict(paint="compound"), dict(paint="compound", age=.9, yellow=1, tip=1, spots=.5), dict(paint="compound", dead=1), dict(paint="compound", age=.15), dict(paint="corolla"), dict(age=.5), dict(paint="fruit")], paint_seed=1600,
    size=.09, wide=.74, outline=(.52, .80), point=.30, run="across", veins=5, rise=.30, sweep=.10, lobes=.20, relief=.00060, pale=.30, rough=.60, leaf=.31,
    leaf_color=(.040, .098, .026), young_color=(.085, .165, .045), dry_color=(.150, .100, .052), stalk_color=(.105, .155, .060), back=(1.45, 1.25, 1.50), through=(3.4, 3.1, 1.6), share=.48, rows=5, cup=.3, lod=2,
    fruit=.029, skins=((.16, .25, .065), (.42, .27, .035), (.55, .11, .018), (.46, .022, .012)),
    flower=dict(across=.024, lobe=.24, upper=1., blunt=1.2, color=(.66, .50, .03), edge_color=(.70, .56, .06), edge=.3, heart=(.62, .40, .02), heart_to=.28, throat=(.55, .36, .02), faded=(.5, .42, .15), dry_color=(.20, .13, .06), relief=.0001, rough=.55),
)
MOSS = dict(
    name="moss", sheet=1024, tile=.10, high=.0075,                      # tile: how much moss the upper half of its picture shows across; high: of the tufts that stand out of it
    leaf_color=(.056, .080, .017), young_color=(.115, .150, .030), deep_color=(.022, .032, .008), dry_color=(.150, .120, .050), back=(1.1, 1.1, 1.1), through=(1.6, 1.6, 1.0), share=.35, cells=(),
)
BIRCH = dict(ELM,
    name="birch", years=14, internode=.030, longest=22, branch_angle=48, angle_spread=10, zigzag=6,
    stems=3, fork=.16, splay=25, stake=.05, weep=.30,      # stems: how many rise from one foot, where they part (m) and how far they lean out (degrees); stake: how straight they are trained; weep: how much thin branches bend down as they grow; sag: how much they give way under their own weight at the end, in radians for each meter of the thinnest twig
    leader=.60, leader_young=.74, full=17500, feed=5, least=4, shade=.15, to_light=.11, to_up=.075, wander=.045, spur=.20, bare_low=14, bare_high=8,
    clear=2.15, clear_year=9, top=5.5, cap=4.80, wide=1.95, room=.20, ring=4.2e-7,
    leaf_long=.058, leaf_wide=.56, leaf_angle=48, leaf_shape=(.42, .98), stem_long=.27, uneven=.01, hang=.75, leaf_sizes=.95,     # leaf_shape: how it swells and narrows; stem_long: where the blade begins in its cell; hang: how much it hangs from its stalk
    veins=7, tooth=.085, leaf_color=(.070, .135, .030), young_color=(.155, .235, .050), back_color=(.125, .180, .075), through=(2.6, 2.1, .75),
    paper=True, bark_deep=1.4, ridge=(.60, .565, .51), crack=(.050, .040, .034), under=(.42, .255, .150), limb=(.27, .175, .125), twig=(.085, .045, .034), roots=6, root_size=.55,
)
HAZEL = dict(ELM,                                                      # a shrub: many stems from one foot, cut back every few years
    name="hazel", years=8, internode=.050, longest=14, branch_angle=50, angle_spread=11, zigzag=8,
    stems=7, fork=.10, splay=21, stake=.0, leader=.58, leader_young=.66, full=3600, feed=5, least=2, shed=.03, shade=.10, to_light=.10, to_up=.045, wander=.05, spur=.25, bare_low=5, bare_high=5,
    clear=.20, clear_year=3, top=1.75, cap=1.70, wide=.95, room=.12, ring=2.4e-7, hull=((-.05, .55),),
    leaf_long=.092, leaf_wide=.535, leaf_angle=55, leaf_shape=(.45, .60), stem_long=.27, uneven=.02, hang=.34,
    veins=7, tooth=.11, leaf_color=(.066, .125, .030), young_color=(.135, .205, .050), back_color=(.120, .165, .072), through=(2.6, 2.1, .78),
    plates=9, plate_long=2.2, bark_deep=.9, ridge=(.185, .145, .105), crack=(.095, .070, .048), twig=(.150, .105, .068), roots=5, root_size=.4,
)
CHERRY = dict(ELM,                                                     # bloom: bunches of flowers along the older twigs, how many in each, how long a flower is with its stalk, and the share of leaves that are out already
    name="cherry", years=13, internode=.036, longest=16, leaves="spiral", branch_angle=52, angle_spread=9, zigzag=4,
    leader=.52, leader_young=.66, full=5200, feed=5, least=3, shade=.13, to_light=.13, to_up=.035, wander=.05, spur=.0, bare_low=5, bare_high=4,
    clear=.95, clear_year=6, top=2.75, cap=2.72, wide=1.30, room=.15, shed=.04, ring=5.2e-7, hull=((-.05, 1.0),),
    leaf_long=.043, leaf_wide=.43, leaf_angle=42, hang=.10, uneven=.005, veins=9, tooth=.04, leaf_color=(.115, .130, .035), young_color=(.190, .105, .050), back_color=(.140, .150, .060), back=(1, 1, 1), through=(1.5, 1.35, 1.25), share=.42, cells=(),
    bloom=dict(bunches=2000, each=(2, 5), long=.076, leaves=.16, color=(.800, .640, .665), edge=(.780, .520, .580), heart=(.560, .175, .260), thread=(.800, .640, .600), pollen=((.620, .430, .090), (.300, .170, .060)), stalk=(.140, .130, .045)),
    instead={2: dict(age=.5), 3: dict(age=.4), 5: dict(age=.9), 6: dict(age=.0)},
    plates=7, plate_long=.35, bark_deep=.9, ridge=(.135, .088, .070), crack=(.050, .030, .024), twig=(.100, .052, .040), roots=6, root_size=.5,
)
GRASS = dict(
    name="grass", leaf_color=(.062, .112, .026), young_color=(.120, .190, .042), dry_color=(.270, .205, .100), back=(1.05, 1.05, 1.05), through=(2.2, 2.2, 1.2), share=.45, cells=(),
)
CLIMBER = dict(POTHOS, name="climber", form="sprawl", thin=5, pick=5, sheet="pothos", size=.150, rows=8, neglect=.20, lod=3, stalk=.10, stalk_r=.0022, stem_r=.0062, internode=.060)
# Plants from under other suns. Each has a file of its own that grows it; what is here are its colors
TALLYFAN = dict(name="tallyfan", leaf_color=(.088, .046, .040), young_color=(.120, .138, .086), rib_color=(.215, .190, .125), stalk_color=(.120, .105, .070), back=(1.55, 1.50, 1.45), through=(3.2, 1.9, 1.1), share=.38)
NIGHTPOD = dict(name="nightpod", leaf_color=(.085, .090, .072), stalk_color=(.075, .062, .050), back=(1, 1, 1), through=(1.3, 1.1, .9), share=.10)
DUSKSCROLL = dict(name="duskscroll", leaf_color=(.200, .140, .180), back=(1, 1, 1), through=(.95, .60, .60), share=.22, cells=(), solid=(3, 6, 7))
MARGINMOSS = dict(name="marginmoss", leaf_color=(.170, .190, .165), back=(1, 1, 1), through=(.95, 1., .85), share=.40, cells=(), solid=(3, 4, 5, 6, 7))
HEARTHLICHEN = dict(name="hearthlichen", leaf_color=(.210, .175, .110), back=(1, 1, 1), through=(1, .85, .6), share=.10, cells=(), solid=(3, 4, 5, 6, 7))
LAMPBEAN = dict(name="lampbean", leaf_color=(.060, .085, .040), back=(1, 1, 1), through=(1, 1, .7), share=.35, cells=(), solid=(3, 5, 7))
MOORVINE = dict(name="moorvine", leaf_color=(.070, .085, .060), back=(1, 1, 1), through=(1.1, .95, .55), share=.34, cells=(), solid=(2, 3, 5, 6, 7))
SALTREED = dict(name="saltreed", leaf_color=(.150, .150, .110), back=(1, 1, 1), through=(1, 1, .8), share=.16, cells=(), solid=(2, 3, 7))
HOUSETREE = dict(name="housetree", leaf_color=(.050, .070, .055), back=(1, 1, 1), through=(1.2, .85, .45), share=.18, cells=(), solid=(3, 6, 7))
IRONTHORN = dict(name="ironthorn", leaf_color=(.050, .052, .055), back=(1, 1, 1), through=(1, 1, 1), share=.0, cells=(), solid=(0, 1, 2, 3, 4, 5, 6, 7))
PALEWARD = dict(name="paleward", leaf_color=(.400, .410, .360), back=(1, 1, 1), through=(.9, .95, .8), share=.35, cells=(), solid=(2, 3, 5, 6, 7))
STOWBURR = dict(name="stowburr", leaf_color=(.130, .120, .060), back=(1, 1, 1), through=(1.3, .9, .5), share=.40, cells=(), solid=(0, 2, 3, 5, 7))
DRYLEAF = dict(name="dryleaf", leaf_color=(.200, .130, .070), back=(1, 1, 1), through=(1, .8, .5), share=.25, cells=(), solid=(3, 7))
KINDS = {"paleward": PALEWARD, "stowburr": STOWBURR, "dryleaf": DRYLEAF, "housetree": HOUSETREE, "ironthorn": IRONTHORN, "moorvine": MOORVINE, "saltreed": SALTREED, "duskscroll": DUSKSCROLL, "marginmoss": MARGINMOSS, "hearthlichen": HEARTHLICHEN, "lampbean": LAMPBEAN, "nightpod": NIGHTPOD, "tallyfan": TALLYFAN, "climber": CLIMBER, "grass": GRASS, "hazel": HAZEL, "cherry": CHERRY, "elm": ELM, "aspidistra": ASPIDISTRA, "lily": LILY, "pothos": POTHOS, "tulip": TULIP, "violet": VIOLET, "daisy": DAISY, "periwinkle": PERIWINKLE, "fern": FERN, "birch": BIRCH, "lettuce": LETTUCE, "chard": CHARD, "basil": BASIL, "tomato": TOMATO, "moss": MOSS}

# A shape of a kind: its seed, its age and where its light comes from (x, y, z: toward the lamps). `set` changes single values of its kind for it alone
SHAPES = {
    "elm_a": dict(kind="elm", seed=4, light=(.30, -.16, 1.0)),
    "elm_b": dict(kind="elm", seed=31, light=(.08, .10, 1.0), years=12, set=dict(top=5.15, wide=1.9, clear=2.0, clear_year=9, full=11500)),     # for a room of 6 m
    "elm_c": dict(kind="elm", seed=65, light=(-.2, .15, 1.0), years=20, set=dict(top=4.9, wide=4.6, leader=.5, clear=1.75, full=10500, room=.28, longest=20, to_up=.010)),     # broad and low: people sit under it
    "elm_young": dict(kind="elm", seed=7, light=(.10, -.10, 1.0), years=7, set=dict(top=3.7, wide=1.1, clear=1.15, clear_year=6, full=3600, room=.16)),
    "birch_a": dict(kind="birch", seed=10, light=(.15, -.15, 1.0)),
    "birch_b": dict(kind="birch", seed=13, light=(-.15, .05, 1.0), years=16, set=dict(stems=2, top=4.9, wide=1.7, full=11500, clear=2.3, clear_year=8, splay=22, weep=0, sag=6, to_up=.10, spur=.6, bare_low=5, bare_high=3, room=.10, shade=.06, shed=.02, longest=30, least=2)),
    "hazel_a": dict(kind="hazel", seed=3, light=(.10, -.10, 1.0)),
    "hazel_b": dict(kind="hazel", seed=12, light=(-.2, .1, 1.0), years=6, set=dict(stems=5, top=1.20, cap=1.15, wide=.66, full=1700, clear=.12)),
    "hazel_bough": dict(kind="hazel", seed=6, light=(.3, -.1, 1.0), years=3, set=dict(stems=1, cut=True, top=.72, cap=.70, wide=.34, full=46, clear=.16, clear_year=3, roots=0, hull=(), leader_young=.56, longest=7)),     # cut, 0.6 m long
    "hazel_bough_dry": dict(kind="hazel", seed=6, light=(.3, -.1, 1.0), years=3, set=dict(stems=1, cut=True, dry=True, hang=1.2, top=.72, cap=.70, wide=.34, full=46, clear=.16, clear_year=3, roots=0, hull=(), leader_young=.56, longest=7)),
    "cherry_a": dict(kind="cherry", seed=5, light=(.10, -.12, 1.0)),
    "cherry_branch": dict(kind="cherry", seed=9, light=(.5, -.1, 1.0), years=5, set=dict(cut=True, top=.70, cap=.68, wide=.30, full=60, clear=.18, clear_year=3, roots=0, hull=(), leader_young=.56, longest=7, bloom=dict(bunches=0, each=(1, 2), long=.076, leaves=0))),     # bare, for a bowl
    "cherry_branch_bloom": dict(kind="cherry", seed=9, light=(.5, -.1, 1.0), years=5, set=dict(cut=True, top=.70, cap=.68, wide=.30, full=60, clear=.18, clear_year=3, roots=0, hull=(), leader_young=.56, longest=7, bloom=dict(bunches=12, each=(1, 3), long=.058, leaves=0))),     # the same one, a few days later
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
    "duskscroll_bloom": dict(kind="duskscroll", high=.175, leaves=((-.030, .175, -.16, .10), (.034, .140, .20, -.08), (-.052, .100, -.42, .05))),
    "marginmoss_band": dict(kind="marginmoss"), "marginmoss_case": dict(kind="marginmoss"),
    "hearthlichen_crust": dict(kind="hearthlichen"), "hearthlichen_stone": dict(kind="hearthlichen"),
    "lampbean_row": dict(kind="lampbean", plants=((-.185, 5), (.0, 6), (.185, 9)), long=.56), "lampbean_single": dict(kind="lampbean", plants=((0, 7),), long=.20), "lampbean_tray": dict(kind="lampbean"),
    # strands: how many climb, over a width and up to a height; round: the radius of the post that they go round
    "moorvine_net": dict(kind="moorvine", seed=5, strands=13, wide=1.50, high=2.20), "moorvine_post": dict(kind="moorvine", seed=9, strands=7, wide=.75, high=2.40, round=.12), "moorvine_young": dict(kind="moorvine", seed=14, strands=5, wide=.60, high=.85),
    "saltreed_bank": dict(kind="saltreed", seed=3, size=(.42, .17), reeds=104, high=.92), "saltreed_clump": dict(kind="saltreed", seed=8, size=(.15, .12), reeds=42, high=.74),
    "housetree_hall": dict(kind="housetree"), "housetree_retired": dict(kind="housetree"),
    # stems: for each its direction, how far it leans and its share of the height
    "ironthorn_bush": dict(kind="ironthorn", high=1.05, stems=((.3, .30, 1.0), (1.9, .50, .80), (3.3, .42, .92), (4.6, .62, .66), (5.5, .25, .55))), "ironthorn_bough": dict(kind="ironthorn"), "oathbeam": dict(kind="ironthorn"),
    "paleward_row": dict(kind="paleward"), "fixings_wall": dict(kind="paleward"), "fixings_planter": dict(kind="paleward"),
    "stowburr_pipe": dict(kind="stowburr", seed=5, long=.95, coils=5, burrs=21), "stowburr_young": dict(kind="stowburr", seed=8, long=.26, coils=2, burrs=4), "stowburr_loose": dict(kind="stowburr"),
    "dryleaf_whole": dict(kind="dryleaf"), "dryleaf_kept": dict(kind="dryleaf"), "dryleaf_piece": dict(kind="dryleaf"),
    "nightpod_wall": dict(kind="nightpod"), "nightpod_patch": dict(kind="nightpod"),
    "tallyfan_row_a": dict(kind="tallyfan"), "tallyfan_row_b": dict(kind="tallyfan"), "tallyfan_single": dict(kind="tallyfan"), "tallyfan_tray": dict(kind="tallyfan"),
    # a climber that nobody has cut back for years. runs: where each stem goes, as x and z on the wall; the plant hangs on a wall .14 m behind it
    "climber_wall": dict(kind="climber", seed=31, light=(.15, -1.0, .7), wall=.14, free=(-1.7, 1.7), wide=3.0, high=2.5, stems=30),
    "climber_pipe": dict(kind="climber", seed=47, light=(.1, -1.0, .1), free=(-1.55, 1.55), wide=2.6, pipe=.055, stems=12, hang=34),      # round a pipe .11 m thick; the pipe is not part of it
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
    # fronds: how many; rolled: young ones that still unroll in the middle
    "fern_a": dict(kind="fern", seed=3, light=(.1, -.2, 1.0), fronds=17, rolled=3, scale=1.0),
    "fern_b": dict(kind="fern", seed=8, light=(-.2, -.1, 1.0), fronds=12, rolled=2, scale=.72),
    "fern_small": dict(kind="fern", seed=12, light=(.1, -.3, 1.0), fronds=10, rolled=1, scale=.48, pot=.085),
    "lettuce_a": dict(kind="lettuce", seed=3, light=(.05, .05, 1.0), leaves=27, scale=1.0),
    "lettuce_b": dict(kind="lettuce", seed=8, light=(-.05, .05, 1.0), leaves=18, scale=.72),
    "lettuce_young": dict(kind="lettuce", seed=5, light=(.05, 0, 1.0), leaves=8, scale=.42),
    "chard_a": dict(kind="chard", seed=4, light=(.05, .05, 1.0), leaves=15, scale=1.0),
    "chard_b": dict(kind="chard", seed=9, light=(-.05, .05, 1.0), leaves=11, scale=.72),
    "chard_young": dict(kind="chard", seed=6, light=(.05, 0, 1.0), leaves=6, scale=.38),
    # high: of its stems; nodes: pairs of leaves on each; bushy: how many of the lower ones have a shoot of their own
    "basil_a": dict(kind="basil", seed=3, light=(.1, -.1, 1.0), stems=4, nodes=8, high=.32, scale=1.0),
    "basil_b": dict(kind="basil", seed=7, light=(-.1, 0, 1.0), stems=4, nodes=6, high=.21, scale=.85),
    "basil_small": dict(kind="basil", seed=11, light=(.1, -.3, 1.0), stems=3, nodes=6, high=.20, scale=.85, pot=.085),
    "basil_sprout": dict(kind="basil", seed=23, light=(.5, -.2, 1.0), stems=1, nodes=2, high=.050, scale=.46, bushy=0, set=dict(rows=10, lod=3)),      # for ration_tin
    "basil_seedling": dict(kind="basil", seed=5, light=(.1, -.1, 1.0), stems=1, nodes=3, high=.085, scale=.62, bushy=0),
    # stake: how high the stick stands that a tomato is tied to; loose: tufts beyond the edge of a patch of moss
    "tomato_a": dict(kind="tomato", seed=4, light=(.1, -.1, 1.0), high=1.60, stake=1.72),
    "tomato_b": dict(kind="tomato", seed=9, light=(-.1, .1, 1.0), high=.95, stake=1.30),
    "tomato_young": dict(kind="tomato", seed=6, light=(.05, -.05, 1.0), high=.32),
    # size: across x and y; high: of its cushions; tufts: how many stand out of the surface
    "grass_tuft_a": dict(kind="grass", seed=3, blades=250, foot=.040, high=.36, ears=9),
    "grass_tuft_b": dict(kind="grass", seed=8, blades=150, foot=.026, high=.24),
    "grass_turf": dict(kind="grass", seed=12, turf=.50, cards=1100, blades=1500, high=.055),     # lay patches 0.5 m apart, each turned
    "moss_cushion": dict(kind="moss", seed=3, size=(.150, .135), high=.055, lumps=7, tufts=1500),
    "moss_patch_a": dict(kind="moss", seed=5, size=(.52, .36), high=.030, lumps=30, tufts=2800, loose=1700),
    "moss_patch_b": dict(kind="moss", seed=9, size=(.34, .30), high=.036, lumps=20, tufts=1700, loose=1150),
}
STATES = ("fresh", "thirsty", "dead")


def of(shape):
    """All values of a shape."""
    q = SHAPES[shape]
    return dict(KINDS[q["kind"]], **q.get("set", {}))
