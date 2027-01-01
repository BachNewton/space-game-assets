"""What the rooms of the station Open Door share: materials, signs, panes that a game draws on, benches, luggage, and the places of plants and of this project's other things.

Import it after interior_kit.start(), because it makes its materials at once, and call pictures() before the first sign or pane.
"""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import interior_kit as kit
import materials
from interior_kit import T3, Y, Z, block, empty, finish, loft, revolve, rounded, sweep

OWN = PAPER = SIGNP = None


def pictures(file, rects, name):
    """The room's own sheet of pictures. Returns its materials for panes, for paper and for signs."""
    global OWN, PAPER, SIGNP
    image = bpy.data.images.load(file)
    kit.RECTS.update(rects)
    OWN = kit.add(kit.material("Display " + name, (.006, .008, .012), 0, .16, 1.5))
    kit.picture(OWN, image)
    PAPER = kit.add(kit.material("Display notices", (.5, .5, .5), 0, .82))
    kit.picture(PAPER, image, "Base Color")
    SIGNP = kit.add(kit.material("Display signs", (.006, .008, .012), 0, .30, .62))
    kit.picture(SIGNP, image)
    kit.picture(SIGNP, image, "Base Color")
    return OWN, PAPER, SIGNP


def looking(p, n):
    """A wall frame at p: -Y along n, out of the wall, X to the right of whoever looks at it."""
    n = Vector(n).normalized()
    return Matrix.Translation(p) @ Matrix(((-n).cross(Z), -n, Z)).transposed().to_4x4()


def dressed(name, set_, color, rough, metal=0, relief=1):
    m = kit.material(name, color, metal, rough)
    materials.dress(m, set_, color, rough, metal, relief)
    return kit.add(m)


WOOD = dressed("Oiled wood", "wood", (.17, .085, .040), .50)
WOODP = dressed("Pale wood", "wood", (.34, .23, .135), .52)
STONE = dressed("Cut stone", "cast", (.20, .195, .185), .78, 0, 1.5)
RUST = dressed("Rust cloth", "canvas", (.22, .060, .030), .90)
OCHRE = dressed("Ochre cloth", "canvas", (.33, .19, .055), .90)
GREENC = dressed("Green cloth", "canvas", (.045, .125, .085), .90)
GREYC = dressed("Gray canvas", "canvas", (.16, .165, .16), .90)
HIDE = dressed("Worn case", "composite", (.060, .042, .030), .62)
STEEL = dressed("Brushed steel", "brushed", (.50, .52, .54), .38, 1, 0)
PLAIN = dressed("Ceiling plates", "ceiling", (.30, .32, .345), .66)
YELLOW = dressed("Floor paint yellow", "painted", (.50, .30, .035), .60)
WHITEP = dressed("Floor paint white", "painted", (.55, .56, .57), .62)
RUSTP = dressed("Rust paint", "painted", (.20, .060, .032), .58)
OCHREP = dressed("Ochre paint", "painted", (.30, .175, .055), .58)
EARTH = dressed("Soil", "cast", (.055, .036, .022), .95, 0, 3)
P, L, S, B, D, BZ, E = kit.PEARL, kit.PALE, kit.SHADE, kit.BLUE, kit.DARK, kit.BRONZE, kit.EDGE


def worn_floor(name, set_, file, side, rough):
    """A floor whose color is one picture of the whole room (worn_floor.py), with the grain of a material set that repeats as always. Draw its UVs in meters from the picture's corner."""
    m = kit.material(name, (.1, .1, .1), 0, rough)
    materials.dress(m, set_, (1, 1, 1), rough)
    nt, times = m.node_tree, side / materials.tile(set_)
    mix = next(n for n in nt.nodes if n.type == "MIX")
    nt.nodes.remove(mix.inputs[6].links[0].from_node)
    for t in [n for n in nt.nodes if n.type == "TEX_IMAGE"]:
        uv, by = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeMapping")
        uv.uv_map, by.vector_type = "UVMap", "POINT"
        by.inputs["Scale"].default_value = (times, times, times)
        nt.links.new(uv.outputs["UV"], by.inputs["Vector"])
        nt.links.new(by.outputs["Vector"], t.inputs["Vector"])
    pic = nt.nodes.new("ShaderNodeTexImage")
    pic.image = bpy.data.images.load(file, check_existing=True)
    nt.links.new(pic.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    nt.nodes.remove(mix)
    m["tile_m"] = side
    return kit.add(m)


def lay_floor(bm, outline, mat, origin, z=0.0, step=1.2):
    """A sheet of such a floor."""
    lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    old = set(bm.faces)
    kit.sheet(bm, outline, z, mat, step=step)
    for f in set(bm.faces) - old:
        f[drawn] = 1
        for lo in f.loops:
            lo[lay].uv = lo.vert.co.x - origin[0], lo.vert.co.y - origin[1]


def cup(bm, M, mat, k=1.0, full=None):
    m = M @ Matrix.Scale(k, 4)
    revolve(bm, [(0, .002), (.026, .002), (.029, .004), (.036, .030), (.038, .080), (.0375, .084), (.0355, .084), (.034, .078), (.032, .030), (.024, .010), (0, .010)], mat, m, 24, closed=False)
    sweep(bm, kit.smooth([m @ Vector(q) for q in ((.034, 0, .070), (.052, 0, .072), (.062, 0, .056), (.054, 0, .032), (.034, 0, .026))], 4), .0042, mat, 8)
    if full is not None:
        revolve(bm, [(0, .058), (.0332, .058)], full, m, 24, closed=False)


def files(bm, M, n, seed=1, open_=False):
    """A pile of case files, laid down by hand, with the edges of their papers in view."""
    r, z = np.random.default_rng(seed), 0.0
    for i in range(n):
        h = r.uniform(.006, .022)
        q = M @ T3(r.uniform(-.015, .015), r.uniform(-.015, .015), z) @ kit.RZ(r.uniform(-9, 9))
        rounded(bm, q @ T3(0, 0, .0012), (.235, .320, .0024), (OCHRE, GREYC, GREENC, OCHRE)[i % 4], .0008, 1)
        rounded(bm, q @ T3(.004, .002, .0024 + h / 2), (.215, .300, h), P, .001, 1)
        rounded(bm, q @ T3(0, 0, h + .0036), (.235, .320, .0024), (OCHRE, GREYC, GREENC, OCHRE)[i % 4], .0008, 1)
        z += h + .0052


SCREENS, COLLIDE, PROPS, RECTS = {}, [], {}, kit.RECTS


def shown(make, mat):
    """Draws with one of this room's pictures in place of the kit's."""
    old, kit.DISPLAY = kit.DISPLAY, mat
    make()
    kit.DISPLAY = old


def sign(bm, m, name, w, both=False, frame_=S):
    """A lit enamel plate. m: the middle of its back, Z out, Y up."""
    h = w * RECTS[name][3] / RECTS[name][2]
    rounded(bm, m @ T3(0, 0, .012), (w + .05, h + .05, .024), frame_, .008)
    shown(lambda: kit.middle(bm, m @ T3(0, 0, .024), w, h, name, r=.012, rim=.008, high=.008, mat=frame_), SIGNP)
    if both:
        sign(bm, m @ T3(0, 0, -.001) @ Matrix.Rotation(math.pi, 4, "Y"), name, w, frame_=frame_)


def pane(name, m, w, h, k, shows, parent=None):
    """A pane of glass that a game draws on. m: its middle, Z out, Y up. The frame round it is the caller's."""
    b = bmesh.new()
    lay = b.loops.layers.uv.verify()
    f = b.faces.new([b.verts.new(m @ Vector((x * w / 2, y * h / 2, 0))) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    f.material_index = OWN
    for lo, q in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lo[lay].uv = kit.picture_uv(k, *q)
    SCREENS[name] = (finish(b, name, parent, recalc=False), shows, w, h)


def prop(file, M, **more):
    """One of the project's other things stands here."""
    n = os.path.basename(file)[:-4]
    PROPS[n] = PROPS.get(n, 0) + 1
    o = empty(f"Prop_{n}_{PROPS[n]:02d}", M.translation, -(M.to_3x3() @ Y))
    o["file"] = file
    for k, v in more.items():
        o[k] = v
    return o


PLANTS = {}
POTS = {"pot_small": .11, "pot_violet": .07, "pot_large": .23, "vase_tulip": 0, "glass_daisy": 0}      # how high the soil is in each. Cut flowers start at the foot of their vase


def plant(shape, p, forward=(0, -1, 0), pot=None, state=None):
    """One shape of plants/, in a pot of plants/pots or straight in the soil at p. state: how it looks at first, where that is not fresh."""
    kind, p = shape.split("_")[0], Vector(p)
    PLANTS[kind] = PLANTS.get(kind, 0) + 1
    if pot:
        o = empty(f"Prop_{pot}_{PLANTS[kind]:02d}_{kind}", p, forward)
        o["file"], o["shape"] = "plants/pots/pots.glb", pot
        p = p + Z * POTS[pot]
    o = empty(f"Plant_{kind}_{PLANTS[kind]:02d}", p, forward)
    o["file"], o["shape"] = f"plants/{kind}/{kind}.glb", shape
    if state:
        o["state"] = state


def hard(name, m, size):
    """Something one bumps into."""
    COLLIDE.append(name)
    block(f"Collision_{name}_{COLLIDE.count(name):02d}", m, size)


def lamp_box(bm, m, w, l, key, case=S, high=.05):
    """A light in a slim case. m: on the ceiling, Z down into the room."""
    rounded(bm, m @ T3(0, 0, high / 2), (w + .06, l + .06, high), case, .012)
    rounded(bm, m @ T3(0, 0, high), (w, l, .012), key, .004)


def settle(F, n=3, cloth=None):
    """A bench with a back, for n people. F: on the floor in its middle; they look along its -Y."""
    w, cloth = n * .62, cloth if cloth is not None else kit.CLOTH

    def make(b):
        for x in (-w / 2 + .16, w / 2 - .16):    # cast feet, bolted down
            loft(b, [[Vector((x + q * t, y, z)) for q, y in ((-1, y0), (1, y0), (1, y1), (-1, y1))] for z, y0, y1, t in ((0, -.27, .27, .035), (.014, -.27, .27, .035), (.03, -.24, .24, .018), (.20, -.16, .20, .016), (.36, -.24, .24, .018), (.385, -.26, .26, .030))], S)
            sweep(b, kit.smooth([Vector((x, .22, .37)), Vector((x, .29, .52)), Vector((x, .35, .86))], 4), .017, S, 10)
            for y in (-.22, .22):
                kit.fastener(b, T3(x, y, .0145), .009)
        for k in range(n):
            x = (k - (n - 1) / 2) * .62
            rounded(b, T3(x, 0, .400), (.585, .52, .032), WOODP, .012, 2)
            kit.cushion(b, T3(x, -.01, .4215), .55, .48, .060, cloth, .02, k, 10, 9, .24)
            rounded(b, T3(x, .325, .70) @ Matrix.Rotation(-.17, 4, "X"), (.585, .024, .34), WOODP, .010, 2)
        for x in (-w / 2 - .005, w / 2 + .005):
            sweep(b, kit.smooth([Vector((x, .30, .62)), Vector((x, .0, .64)), Vector((x, -.20, .63)), Vector((x, -.235, .55)), Vector((x, -.22, .39))], 5), .014, S, 10)
    name = kit.count("Settle")
    kit.place(name, kit.again(f"Settle_{n}_{cloth}", make), F)
    hard("Settle", F @ T3(0, .04, .42), (w, .62, .84))
    for k in range(n):
        kit.SEATS.append(((F @ T3((k - (n - 1) / 2) * .62, -.06, 0)).translation, -(F.to_3x3() @ Y), None))


BAGS = {}


def bag(kind, M):
    """Luggage. Each kind is one mesh."""
    def case(b):
        rounded(b, T3(0, 0, .29), (.44, .19, .54), HIDE, .035, 3)
        for z in (.13, .45):
            rounded(b, T3(0, 0, z), (.452, .202, .030), S, .004, 1)
        for x in (-.13, .13):
            rounded(b, T3(x, -.103, .45), (.05, .016, .055), BZ, .004, 1)
        sweep(b, kit.smooth([Vector((-.08, 0, .555)), Vector((-.07, 0, .60)), Vector((.07, 0, .60)), Vector((.08, 0, .555))], 4), .010, D, 10)
        for x in (-.18, .18):
            for y in (-.07, .07):
                rounded(b, T3(x, y, .012), (.03, .03, .026), D, .006, 1)

    def duffel(b):
        rows = []
        for t in np.linspace(0, 1, 15):
            k = (1 - abs(2 * t - 1) ** 5) ** .5 * (1 + .05 * math.sin(9 * t)) if 0 < t < 1 else .02
            rows.append([Vector(((t - .5) * .74, .165 * k * math.cos(q), .155 + .155 * k * max(math.sin(q), -.93) * (1 - .10 * math.sin(7 * t + 2 * q)))) for q in np.linspace(0, math.tau, 22, endpoint=False)])
        loft(b, rows, GREENC)
        for x in (-.17, .17):
            sweep(b, kit.smooth([Vector((x, -.168, .10)), Vector((x * .9, -.15, .25)), Vector((x * .5, -.05, .38)), Vector((0, -.02, .40)), Vector((-x * .0, .0, .40))], 5), .011, HIDE, 8)
            sweep(b, kit.smooth([Vector((x, y * .172, .155 + .165 * s_)) for y, s_ in ((-.3, -.9), (-1, 0), (-.7, .72), (0, 1.0), (.7, .72), (1, 0), (.3, -.9))], 4), .010, HIDE, 8)

    def bundle(b):                               # a blanket with everything in it, tied twice
        rows = []
        for t in np.linspace(0, 1, 13):
            k = math.sin(math.pi * (t * .92 + .04)) ** .55 * (1 - .22 * (math.exp(-((t - .33) / .05) ** 2) + math.exp(-((t - .67) / .05) ** 2)))
            rows.append([Vector((.25 * k * math.cos(q) * (1 + .07 * math.sin(5 * q + 9 * t)), (t - .5) * .62, .20 + .20 * k * max(math.sin(q), -.96) * (1 + .06 * math.sin(3 * q + 4 * t)))) for q in np.linspace(0, math.tau, 24, endpoint=False)])
        loft(b, rows, RUST)
        for y in (-.105, .105):
            sweep(b, [Vector((.205 * math.cos(q), y, .20 + .168 * max(math.sin(q), -1))) for q in np.linspace(0, math.tau, 25)], .008, OCHRE, 6)

    def chest(b):                                # a family's box, with its corners mended
        rounded(b, T3(0, 0, .20), (.72, .42, .36), WOOD, .010, 2)
        rounded(b, T3(0, 0, .405), (.74, .44, .055), WOOD, .010, 2)
        for x in (-.35, .35):
            for y in (-.205, .205):
                rounded(b, T3(x, y, .20), (.05, .05, .375), STEEL, .006, 1)
        rounded(b, T3(0, -.222, .36), (.09, .016, .12), BZ, .004, 1)
        for x in (-.372, .372):
            sweep(b, kit.smooth([Vector((x, -.08, .27)), Vector((x * 1.08, -.06, .25)), Vector((x * 1.08, .06, .25)), Vector((x, .08, .27))], 4), .011, D, 8)

    def trolley(b):
        rounded(b, T3(0, 0, .175), (.62, 1.02, .030), S, .012, 2)
        for x in (-.24, .24):
            for y in (-.38, .38):
                m = T3(x, y, .065) @ Matrix.Rotation(math.pi / 2, 4, "Y")
                revolve(b, [(.063, -.016), (.065, -.012), (.065, .012), (.063, .016), (.030, .018), (.030, -.018)], [D, D, D, S, S, S], m, 20)
                rounded(b, T3(x, y, .125), (.055, .06, .075), S, .008, 1)
        sweep(b, kit.smooth([Vector((-.26, .47, .18)), Vector((-.26, .52, .6)), Vector((-.24, .58, .98)), Vector((.24, .58, .98)), Vector((.26, .52, .6)), Vector((.26, .47, .18))], 6), .015, STEEL, 12)
        rounded(b, T3(0, .525, .62), (.50, .012, .05), STEEL, .004, 1)
    make = dict(case=case, duffel=duffel, bundle=bundle, chest=chest, trolley=trolley)[kind]
    kit.place(kit.count(f"Bag_{kind.title()}"), kit.again("Bag_" + kind, make), M)
    BAGS[kind] = BAGS.get(kind, 0) + 1

def panes():
    """Every pane gets the second map that a game draws by, and says what it shows. Call it after kit.tidy()."""
    for name, (ob, shows, w, h) in SCREENS.items():
        me = ob.data
        lay = me.uv_layers.new(name="Screen")
        for lo, q in zip(me.polygons[0].loop_indices, ((0, 1), (1, 1), (1, 0), (0, 0))):
            lay.data[lo].uv = q[0], 1 - q[1]
        me.uv_layers[0].active_render = True
        ob["shows"], ob["format"], ob["width_m"], ob["height_m"] = shows, "2D", round(w, 3), round(h, 3)
