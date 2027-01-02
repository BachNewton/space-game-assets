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
from interior_kit import T3, Y, Z, block, empty, finish, flat_at, loft, revolve, rounded, sweep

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
HANDLED = dressed("Handled wood", "wood", (.43, .315, .20), .30)                 # where hands and arms have lain for years
ENAMEL = [dressed(f"Enamel {k + 1}", "painted", c, q) for k, (c, q) in enumerate((((.355, .385, .425), .50), ((.385, .410, .445), .44), ((.37, .395, .425), .56)))]       # wall panels of three deliveries
ENAMELB = [dressed(f"Blue enamel {k + 1}", "painted", c, q) for k, (c, q) in enumerate((((.022, .068, .165), .38), ((.027, .077, .175), .46)))]
PANELW = [WOODP, dressed("Pale wood, darker", "wood", (.305, .20, .115), .50)]
BOARDS = [dressed(f"Floor board {k + 1}", "wood", c, q) for k, (c, q) in enumerate((((.110, .060, .031), .58), ((.135, .074, .038), .54), ((.092, .050, .027), .60), ((.20, .130, .076), .36), ((.235, .158, .098), .32)))]       # the last two are worn pale
RUBBER = dressed("Bumper rubber", "composite", (.020, .022, .026), .72)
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
    gloss = next(n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image.name.endswith("_orm.jpg"))           # how smooth it is, from the room's picture as well
    nt.links.remove(gloss.inputs["Vector"].links[0])
    gloss.image = bpy.data.images.load(file.replace(".jpg", "_orm.jpg"), check_existing=True)
    gloss.image.colorspace_settings.name = "Non-Color"
    for n in [n for n in nt.nodes if n.type == "MATH"]:
        n.inputs[1].default_value = 0 if any(k.to_socket.name == "Metallic" for k in n.outputs[0].links) else 1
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


def paper(bm, m, w, h, key, curl=0.0, lift=.0009):
    """A single sheet with one of the room's pictures on it. m: the middle of its lower side, Z up. curl: how far its upper edge has risen."""
    lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    n = 6 if curl else 1
    V = [[bm.verts.new(m @ Vector((x * w / 2, y * h / n, lift + curl * max(0, y / n - .35) ** 2 * 2.4))) for x in (-1, 1)] for y in range(n + 1)]
    for y in range(n):
        f = bm.faces.new((V[y][0], V[y][1], V[y + 1][1], V[y + 1][0]))
        f.material_index, f[drawn] = PAPER, 1
        for lo, q in zip(f.loops, ((0, y / n), (1, y / n), (1, (y + 1) / n), (0, (y + 1) / n))):
            lo[lay].uv = kit.picture_uv(key, *q)


def files(bm, M, n, seed=1, open_=False):
    """Case files as somebody put them down: covers of card, sheets that don't quite lie flush, a colored tab, a band round the thick ones and a label on the top one."""
    r, z = np.random.default_rng(seed), 0.0
    for i in range(n):
        h, cover = r.uniform(.006, .022), (OCHRE, GREYC, GREENC, OCHRE)[(i + seed) % 4]
        q = M @ T3(r.uniform(-.015, .015), r.uniform(-.015, .015), z) @ kit.RZ(r.uniform(-9, 9))
        kit.slab(bm, q @ T3(0, 0, .0022), .235, .320, .0022, cover, .006, edge=.0007, step=1)
        sheets = max(3, round(h / .0024))
        for k in range(sheets):                  # each of these is a few sheets
            t = h / sheets
            rounded(bm, q @ T3(.004 + r.normal(0, .0016), .002 + r.normal(0, .0022), .0024 + t * (k + .5)) @ kit.RZ(r.normal(0, .5)), (.215, .300, t * .90), P if k % 3 else kit.PALE, .0003, 1)
        kit.slab(bm, q @ T3(-.001, 0, h + .0048) @ Matrix.Rotation(math.radians(r.uniform(.1, .7)), 4, "Y"), .235, .320, .0022, cover, .006, edge=.0007, step=1)
        for k in range(r.integers(1, 4)):        # tabs that say where to look
            rounded(bm, q @ T3(.131, -.10 + .065 * k, .004 + h * r.uniform(.2, .8)), (.024, .026, .0010), (RUSTP, B, OCHREP)[k], .0003, 1)
        if h > .014:
            x = r.uniform(-.05, .05)
            loft(bm, [[q @ Vector((x + u, y, zz)) for y, zz in ((-.1612, -.0002), (-.1612, h + .0074), (.1612, h + .0074), (.1612, -.0002))] for u in (-.004, .004)], HIDE, closed=False, cap=False)
            loft(bm, [[q @ Vector((x + u, y, zz)) for y, zz in ((.1620, -.0002), (.1620, h + .0086), (-.1620, h + .0086), (-.1620, -.0002))] for u in (-.004, .004)], HIDE, closed=False, cap=False)
        if i == n - 1 and "LABEL" in RECTS:
            paper(bm, q @ T3(-.03, .055, h + .0098), .10, .070, "LABEL")
        z += h + .0100
    if "NOTE_0" in RECTS and n < 4:              # a sheet that was taken out and not put back
        q = M @ T3(.19 * (1 if seed % 2 else -1), -.17, 0) @ kit.RZ(r.uniform(-24, 24))
        for k in range(1 + seed % 3):
            paper(bm, q @ T3(r.normal(0, .01), r.normal(0, .01), .0026 * k) @ kit.RZ(r.normal(0, 4)), .210, .297, ("NOTE_0", "FORM", "NOTE_1")[(seed + k) % 3], .006 * (k == seed % 3))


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
    """A light in its housing: a back plate on the ceiling, a slim case with end caps, and a pane held by clips. m: on the ceiling, Z down into the room."""
    w_, l_, turn = (w, l, 0) if w >= l else (l, w, 90)
    m = m @ kit.RZ(turn)
    rounded(bm, m @ T3(0, 0, .006), (w_ * .92, l_ * .55, .014), D, .004, 1)
    loft(bm, [[m @ Vector((x, y, z)) for x, y in kit.flat_ring(w_ + .07, l_ + .07, .018, g)] for g, z in ((-.022, .012), (-.004, .018), (0, .024), (0, high - .004), (-.004, high), (-.030, high), (-.034, high - .006))], case, cap=False)
    rounded(bm, m @ T3(0, 0, high - .002), (w_, l_, .012), key, .004)
    for x in (-1, 1):
        rounded(bm, m @ T3(x * (w_ / 2 + .040), 0, high / 2 + .008), (.022, l_ + .078, high - .010), BZ, .005, 2)
        for y in (-1, 1):
            screw(bm, m @ T3(x * (w_ / 2 + .051), y * l_ * .3, high / 2 + .008) @ Matrix.Rotation(math.pi / 2 * x, 4, "Y"))
    for k in range(max(1, round(w_ / .9))):
        x = -w_ / 2 + w_ * (k + .5) / max(1, round(w_ / .9))
        for y in (-1, 1):
            rounded(bm, m @ T3(x, y * (l_ / 2 + .006), high + .004), (.040, .030, .010), case, .003, 1)


# ================================================================ walls, ceilings and floors as this station's people build them
def run(bm, F, x0, x1, section, mats):
    """A bar along a wall. section: closed outline of (y, z); mats: an index, or one for each side."""
    loft(bm, [[F @ Vector((x, y, z)) for y, z in section] for x in (x0, x1)], mats if isinstance(mats, int) else lambda i, k: mats[k])


def panel(bm, F, x0, x1, z0, z1, mat, gap=.005, thick=.016, r=.010):
    """One wall panel with its face at y = 0: rounded corners, an edge that catches the light, and a dark joint round it."""
    w, h = x1 - x0 - gap, z1 - z0 - gap
    m = F @ facing_((x0 + x1) / 2, (z0 + z1) / 2)
    r = min(r, w / 3, h / 3)
    loft(bm, [[m @ Vector((x, y, z)) for x, y in kit.flat_ring(w, h, r, g, n=3)] for g, z in ((0, -thick), (0, -.0030), (-.0009, -.0009), (-.0030, 0))], mat, cap=False, uv=False)
    ring = [bm.verts.new(m @ Vector((x, y, 0))) for x, y in kit.flat_ring(w, h, r, -.0030, n=3)]
    bm.faces.new(ring).material_index = mat


def facing_(x, z, y=0.0):
    return kit.facing((x, y, z), -Y)


def cut(spans, gaps):
    """What is left of (from, to) after the gaps are taken out."""
    for a, b in gaps:
        spans = [q for x0, x1 in spans for q in ((x0, min(x1, a)), (max(x0, b), x1)) if q[1] - q[0] > .02]
    return spans


def clad(bm, F, half, top, zones, holes, rng, wide=1.5, deep=.016, near=3.3):
    """A wall: a dark back, and panels on it. zones: (from, to, materials or a function of x that gives them). holes: (middle, width, from, to). near: up to here its fasteners show. Returns where its joints are."""
    lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    main = sorted({-half, half, *[c + s_ * w / 2 for c, w, _, _ in holes for s_ in (-1, 1)]})
    cols = []
    for a, b in zip(main, main[1:]):
        n = max(1, round((b - a) / wide))
        cols += [(a + (b - a) * i / n, a + (b - a) * (i + 1) / n) for i in range(n) if b - a > .004]
    zs = sorted({0, top, *[z for _, _, lo, hi in holes for z in (lo, hi)]})
    over = lambda x, z: any(abs(x - c) < w / 2 and lo < z < hi for c, w, lo, hi in holes)       # noqa: E731
    for x0, x1 in cols:
        for z0, z1 in zip(zs, zs[1:]):
            if not over((x0 + x1) / 2, (z0 + z1) / 2):
                f = bm.faces.new([bm.verts.new(F @ Vector((x, deep, z))) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))])
                f.material_index = D
    for z0, z1, mats in zones:
        for x0, x1 in cols:
            x = (x0 + x1) / 2
            choice = mats(x) if callable(mats) else mats
            for a, b in cut([(z0, z1)], [(lo, hi) for c, w, lo, hi in holes if abs(x - c) < w / 2]):
                if b - a > .05 and x1 - x0 > .03:
                    panel(bm, F, x0, x1, a, b, rng.choice(choice), thick=deep)
                    if b < near and x1 - x0 > .4 and b - a > .4:
                        for u in (x0 + .045, x1 - .045):
                            for v in (a + .045, b - .045):
                                kit.fastener(bm, F @ facing_(u, v), .0065)
    return [c for c, _ in cols[1:]]


def skirting(bm, F, spans, bumper=True):
    """The foot of a wall: a dark plinth with the fine line of light that the ships have, and above it a rubber rail that takes the knocks of trolleys and trunks."""
    for a, b in spans:
        run(bm, F, a, b, [(.014, 0), (-.034, 0), (-.034, .046), (-.030, .046), (-.030, .056), (-.034, .056), (-.034, .086), (-.028, .094), (.014, .094)], [D, D, D, kit.GUIDE, D, D, D, D, D])
        if not bumper or b - a < .6:
            continue
        a, b = a + .06, b - .06
        run(bm, F, a, b, [(.0, .232), (-.030, .232), (-.030, .318), (.0, .318)], S)
        n = max(1, round((b - a) / 2.4))
        for i in range(n):
            x0, x1 = a + (b - a) * i / n + .004, a + (b - a) * (i + 1) / n - .004
            run(bm, F, x0, x1, [(-.030, .242), (-.046, .242), (-.056, .250), (-.060, .262), (-.060, .288), (-.056, .300), (-.046, .308), (-.030, .308)], RUBBER)
            for x in (x0 + .10, x1 - .10):
                kit.fastener(bm, F @ kit.facing((x, -.0605, .275), -Y), .008)
        for x in (a - .012, b + .012):
            rounded(bm, F @ T3(x, -.032, .275), (.030, .062, .100), BZ, .012, 3)


def handrail(bm, F, spans, z=.99, d=.085, r_=.019):
    """The dark grip rail on bronze brackets of the hallways, for a straight wall."""
    for a, b in spans:
        if b - a < .7:
            continue
        sweep(bm, [F @ Vector(q) for q in ((a, .005, z), (a, -.045, z), (a + .012, -.073, z), (a + .045, -d, z), *[(a + (b - a) * k / 6, -d, z) for k in range(1, 6)], (b - .045, -d, z), (b - .012, -.073, z), (b, -.045, z), (b, .005, z))], r_, E, 16)
        for x in (a, b):
            revolve(bm, [(r_ * 1.9, .001), (r_ * 1.9, .004), (r_ * 1.6, .008), (r_, .008)], BZ, F @ kit.facing((x, 0, z), -Y), 24, closed=False)
        n = max(1, round((b - a) / 1.3))
        for k in range(n):
            x = a + (b - a) * (k + .5) / n
            sweep(bm, kit.smooth([F @ Vector((x, -u, z + v)) for u, v in ((0, -.085), (.035, -.083), (.072, -.062), (d, -.014))], 4), .0075, BZ, 10)
            revolve(bm, [(.022, 0), (.022, .004), (.018, .007), (0, .007)], BZ, F @ kit.facing((x, 0, z - .085), -Y), 20, closed=False)


def cover(bm, F, x, z, w, h, mat):
    """A plate over what is behind the wall."""
    kit.plate(bm, flat_at(F @ facing_(x - w / 2, z - h / 2)), w, h, mat, .008, .018, w > .25)


def outlet(bm, F, x, z, w=.60, h=.22, slats=6):
    kit.vent(bm, flat_at(F @ facing_(x - w / 2, z - h / 2)), w, h, slats)


def pipe(bm, pts, r_, mat, every=1.2, n=None):
    """A pipe with clamps that hold it to what runs along it. n: the way away from the wall or the ceiling."""
    sweep(bm, kit.smooth(pts, 1) if len(pts) < 2 else pts, r_, mat, 12)
    for a, b in zip(pts, pts[1:]):
        a, b = Vector(a), Vector(b)
        far, t = (b - a).length, (b - a).normalized()
        for k in range(int(far / every)):
            p = a + t * (every * (k + .5))
            loops = [[p + t * (q * .013) + (n * math.cos(v) + t.cross(n) * math.sin(v)) * (r_ + o) for v in [math.tau * j / 14 for j in range(14)]] for q, o in ((-1, .001), (-1, .005), (1, .005), (1, .001))]
            loft(bm, loops, S, cap=False)
            rounded(bm, Matrix.Translation(p - n * (r_ + .010)) @ Matrix((t, n.cross(t), n)).transposed().to_4x4(), (.026, r_ * 2 + .05, .020), S, .003, 1)


def duct(bm, a, b, r_, top, mat=None, out=()):
    """A round air duct with its joints, on hangers. out: places along it, 0 to 1, where air comes out underneath."""
    a, b = Vector(a), Vector(b)
    t, far = (b - a).normalized(), (b - a).length
    M = Matrix.Translation(a) @ Matrix((t.cross(Z), Z, t)).transposed().to_4x4()
    mat = S if mat is None else mat
    revolve(bm, [(r_, 0), (r_, far)], mat, M, 32, closed=False, exact=True)
    for x in (0, far):
        revolve(bm, [(r_ + .006, -.01), (r_ + .006, .01), (0, .01)] if x else [(0, -.01), (r_ + .006, -.01), (r_ + .006, .01)], mat, M @ T3(0, 0, x), 32, closed=False, exact=True)
    n = max(1, round(far / 1.5))
    for k in range(1, n):
        x = far * k / n
        revolve(bm, [(r_ - .001, -.020), (r_ + .011, -.016), (r_ + .011, -.002), (r_ + .004, -.001), (r_ + .004, .001), (r_ + .011, .002), (r_ + .011, .016), (r_ - .001, .020)], mat, M @ T3(0, 0, x), 32, closed=False, exact=True)
        for s_ in (-1, 1):
            c = a + t * (x + .12) + t.cross(Z) * (s_ * (r_ + .006))
            sweep(bm, [c, Vector((c.x, c.y, top))], .005, S, 6)
    for o in out:
        c = a + t * far * o - Z * r_
        rounded(bm, Matrix.Translation(c + Z * .01) @ Matrix((t, Z.cross(t), Z)).transposed().to_4x4(), (.46, r_ * 1.3, .07), mat, .006, 1)
        kit.vent(bm, flat_at(Matrix.Translation(c - Z * .0255) @ Matrix((t, -Z.cross(t), -Z)).transposed().to_4x4() @ T3(-.20, -r_ * .5)), .40, r_, 4)


def tray(bm, a, b, top, rng, wide=.26, cables=7):
    """A tray of cables under the ceiling."""
    a, b = Vector(a), Vector(b)
    t, far = (b - a).normalized(), (b - a).length
    M = Matrix.Translation(a) @ Matrix((t, Z.cross(t), Z)).transposed().to_4x4()
    for s_ in (-1, 1):
        loft(bm, [[M @ Vector((x, s_ * (wide / 2 + y), z)) for y, z in ((0, 0), (.018, 0), (.018, .004), (.004, .004), (.004, .062), (0, .062))] for x in (0, far)], S)
    for k in range(int(far / .32) + 1):
        rounded(bm, M @ T3(.03 + .32 * k, 0, .006), (.030, wide, .010), S, .002, 1)
    for k in range(int(far / 1.6) + 1):
        for s_ in (-1, 1):
            p = M @ Vector((min(.10 + 1.6 * k, far - .05), s_ * (wide / 2 + .012), .03))
            sweep(bm, [p, Vector((p.x, p.y, top))], .004, S, 6)
    for k in range(cables):
        y, r_ = (k - (cables - 1) / 2) * (wide - .05) / cables, rng.choice((.007, .009, .012))
        sweep(bm, [M @ Vector((x, y + rng.uniform(-.0014, .0014), .012 + r_)) for x in np.linspace(0, far, max(3, int(far / .8)))], r_, (D, E, RUBBER, B, D, RUSTP, E)[k % 7], 7)


def sensor(bm, p):
    """A smoke detector with a small nozzle beside it. p: on the ceiling."""
    m = Matrix.Translation(p) @ Matrix.Rotation(math.pi, 4, "X")
    revolve(bm, [(.062, 0), (.062, .012), (.050, .020), (.050, .026), (.042, .040), (.020, .046), (0, .046)], [P, P, D, P, P, P], m, 28, closed=False)
    revolve(bm, [(.026, 0), (.026, .006), (.008, .010), (.008, .040), (.020, .046), (.020, .049), (0, .050)], BZ, m @ T3(.16, 0), 16, closed=False)


def frame_rib(bm, path, along, mat=None, deep=.17, wide=.24, face=None):
    """A flanged frame of the station that follows a path of points. along: the way of its width."""
    mat, face, rows = S if mat is None else mat, S if face is None else face, []
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        n = along.cross(t).normalized()
        h, f = wide / 2, wide / 2 - .045
        rows.append([p + along * u + n * v for u, v in ((-f, -.02), (f, -.02), (f, deep - .034), (h, deep - .030), (h, deep - .004), (h - .005, deep), (.5 * h, deep), (-.5 * h, deep), (5e-3 - h, deep), (-h, deep - .004), (-h, deep - .030), (-f, deep - .034))])
    loft(bm, rows, lambda i, k: (mat, mat, mat, BZ, BZ, mat, face, mat, BZ, BZ, mat, mat)[k])


def boards(bm, M, x0, x1, y0, y1, walked, rng, clip=None, w=.158, long_=2.4):
    """Real floor boards along Y of M, each with a bevel. walked(x, y): how much people walk there, 0 to 1; the boards there are pale and smooth. clip: a convex outline, counterclockwise."""
    lay, drawn = bm.loops.layers.uv.verify(), bm.faces.layers.int.get("drawn") or bm.faces.layers.int.new("drawn")
    n = max(1, round((x1 - x0) / w))
    w = (x1 - x0) / n

    def inside_(ps):
        for a, b in zip(clip, clip[1:] + clip[:1]) if clip else ():
            side, out = lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]), []
            for p, q in zip(ps, ps[1:] + ps[:1]):
                s0, s1 = side(p), side(q)
                if s0 >= 0:
                    out.append(p)
                if (s0 < 0) != (s1 < 0):
                    t = s0 / (s0 - s1)
                    out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
            ps = out
            if len(ps) < 3:
                return []
        return ps
    for i in range(n):
        y = y0 - rng.uniform(.2, long_ - .2)
        while y < y1:
            a, b = max(y, y0), min(y + long_, y1)
            y += long_
            if b - a < .03:
                continue
            g, e, u0, u1 = .0016, .0028, x0 + w * i, x0 + w * (i + 1)
            box_ = lambda q: [(u0 + q, a + q), (u1 - q, a + q), (u1 - q, b - q), (u0 + q, b - q)]                # noqa: E731
            top, low = inside_(box_(g + e)), inside_(box_(g))
            if len(top) < 3:
                continue
            pale = rng.random() < walked((u0 + u1) / 2, (a + b) / 2)
            mat, shift, off = BOARDS[rng.choice((3, 4)) if pale else rng.randrange(3)], rng.uniform(0, 5), rng.uniform(0, 5)
            T = [bm.verts.new(M @ Vector((*p, 0))) for p in top]
            faces = [(T, top)]
            if len(low) == len(top):
                K = [bm.verts.new(M @ Vector((*p, -.0045))) for p in low]
                m = len(top)
                faces += [((K[j], K[(j + 1) % m], T[(j + 1) % m], T[j]), (low[j], low[(j + 1) % m], top[(j + 1) % m], top[j])) for j in range(m)]
            for vs, uv in faces:
                f = bm.faces.new(vs)
                f.material_index, f[drawn] = mat, 1
                for lo, (p, q) in zip(f.loops, uv):
                    lo[lay].uv = q + off, p - u0 + shift


def pad(bm, place_, w, l, h, mat, seed=0, piping=True, nu=11, nv=8):
    """A sewn pad that is fixed to something: only what one sees of it. place_(x, y, z): where a point of it goes; z is 0 underneath."""
    us, vs = np.sin(np.linspace(-1, 1, nu) * math.pi / 2), np.sin(np.linspace(-1, 1, nv) * math.pi / 2)
    rise = lambda u, v: h * (.42 + .58 * (max(0, 1 - abs(u) ** 2.8) * max(0, 1 - abs(v) ** 2.8)) ** .46 * (1 + .05 * math.sin(3.1 * u + seed) * math.cos(2.7 * v + 2 * seed)))            # noqa: E731
    flat = lambda u, v: (w / 2 * u * (1 - .012 * (1 - v * v)), l / 2 * v * (1 - .012 * (1 - u * u)))         # noqa: E731
    loft(bm, [[Vector(place_(*flat(u, v), rise(u, v))) for v in vs] for u in us], mat, closed=False, cap=False)
    ring_ = [(u, -1) for u in us] + [(1, v) for v in vs[1:]] + [(u, 1) for u in us[-2::-1]] + [(-1, v) for v in vs[-2:0:-1]]
    out = lambda u, v, o, z: Vector(place_(flat(u, v)[0] + o * u * (abs(u) == 1), flat(u, v)[1] + o * v * (abs(v) == 1), z))           # noqa: E731
    e = h * .42
    rows = [(0, e), (.0015, e + .0040), (.0065, e + .0030), (.0080, e - .0015), (.0045, e - .0055), (.0005, e - .0060), (.0005, 0)] if piping else [(0, e), (.002, e - .002), (.002, 0)]
    loft(bm, [[out(u, v, o, z) for u, v in ring_] for o, z in rows], mat, cap=False)


def screw(bm, m, r_=.0055):
    """The small domed head of a screw. m: Z out of the surface."""
    revolve(bm, [(r_, -.001), (r_ * .85, .0016), (0, .002)], S, m, 5, closed=False, exact=True)


def settle(F, n=3, cloth=None):
    """A bench with a back, for n people: seats and backs of molded plywood with padded covers, on cast feet. F: on the floor in its middle; they look along its -Y."""
    w, cloth = n * .62, cloth if cloth is not None else kit.CLOTH

    def make(b):
        rounded(b, T3(0, .02, .350), (w - .16, .070, .050), S, .010, 2)            # the beam that carries them all
        for x in (-w / 2 + .16, w / 2 - .16):    # cast feet, bolted down
            loft(b, [[Vector((x + q * t, y, z)) for q, y in ((-1, y0), (1, y0), (1, y1), (-1, y1))] for z, y0, y1, t in ((0, -.262, .262, .033), (.004, -.27, .27, .036), (.014, -.27, .27, .036), (.019, -.264, .264, .032), (.03, -.24, .24, .020), (.10, -.19, .215, .017), (.20, -.16, .20, .016), (.30, -.19, .215, .017),
                                                                                                  (.355, -.235, .235, .020), (.366, -.25, .25, .033), (.3795, -.25, .25, .033))], S)
            for y in (-.235, .235):
                revolve(b, [(.018, .0135), (.018, .018), (.011, .0185), (.010, .028), (0, .029)], S, T3(x, y), 6, closed=False)
            for y in (-.17, .19):                # bolts through the plate under the seat
                revolve(b, [(.012, 0), (.012, .006), (0, .007)], S, T3(x + .026, y, .3665) @ Matrix.Rotation(math.pi, 4, "X"), 8, closed=False)
        for k in range(n):
            x = (k - (n - 1) / 2) * .62
            loft(b, [[Vector((x + u, v, z)) for u, v in kit.flat_ring(.585, .52, .050, g, n=4)] for z, g in ((.387, -.003), (.3965, 0), (.3972, -.0006), (.4053, -.0006), (.4060, 0), (.4130, 0), (.4150, -.003))], lambda i, k: WOOD if i == 2 else WOODP)         # plies, as the edge shows
            for v, d_, h in ((.070, .330, .058), (-.184, .150, .064)):             # the pad is sewn in two: where one sits, and a roll under the knees
                pad(b, lambda px, py, pz, v=v: (x + px, v + py, .4150 + pz), .545, d_, h, cloth, k + round(h * 1000))
            M = T3(x, .300, .640) @ Matrix.Rotation(-.17, 4, "X")                  # the back, bent round whoever sits there
            shell = lambda u, v, o=0.0: M @ Vector((u, -.052 * (abs(u) / .29) ** 2.2 + o, v))      # noqa: E731
            us, vs = np.linspace(-.29, .29, 9), (-.155, -.145, -.08, .08, .175, .188)
            pinch = lambda v: 1 - .045 * max(0, (abs(v - .016) - .12) / .06) ** 2                  # noqa: E731
            kit.cloth(b, [[shell(u * pinch(v), v) for v in vs] for u in us], .017, WOODP, .45)
            kit.cloth(b, [[shell(u * pinch(v) * .9985, v * .9985 + .00002, .0003) for v in (-.1555, .1885)] for u in us], .006, WOOD, 1.9)        # its middle ply shows at the edge
            for i, (v, high) in enumerate(((-.052, .155), (.098, .115))):
                pad(b, lambda px, py, pz, v=v: shell(px, v + py, -.0088 - pz), .46, high, .034, cloth, k * 2 + i, False, 9, 6)
            for u in (-.15, .15):                # uprights behind it, in sleeves, and the screws that hold the back
                sweep(b, kit.smooth([Vector((x + u, .215, .352)), Vector((x + u, .262, .375)), Vector((x + u, .296, .47)), Vector((x + u, .336, .68)), Vector((x + u, .355, .79))], 2), .0135, S, 8)
                revolve(b, [(.021, 0), (.021, .034), (.016, .038)], S, Matrix.Translation((x + u, .290, .45)) @ Matrix.Rotation(-.20, 4, "X"), 9, closed=False)
                for v in (-.06, .10):
                    p = shell(u, v, .0095)
                    rounded(b, Matrix.Translation(p) @ M.to_3x3().to_4x4(), (.050, .010, .030), S, .003, 1)
                    for s_ in (-.017, .017):
                        screw(b, Matrix.Translation(p + M.to_3x3() @ Vector((s_, .0055, 0))) @ M.to_3x3().to_4x4() @ kit.facing((0, 0, 0), Y))
        for s_, x in ((-1, -w / 2 - .005), (1, w / 2 + .005)):                     # arms: a steel bow, and on it a pad of wood, pale where hands have lain
            sweep(b, kit.smooth([Vector((x, .215, .392)), Vector((x, .235, .47)), Vector((x, .20, .600)), Vector((x, .12, .622)), Vector((x, -.14, .622)), Vector((x, -.215, .600)), Vector((x, -.232, .50)), Vector((x, -.215, .392))], 3), .0125, S, 8)
            for y in (.215, -.215):
                revolve(b, [(.026, 0), (.026, .006), (.019, .009), (.017, .030), (.0135, .032)], S, T3(x, y, .386), 9, closed=False)
                rounded(b, T3(x - s_ * .030, y, .381), (.085, .045, .010), S, .003, 1)
            rows, ys = [], .1900 * np.sin(np.linspace(-1, 1, 10) * 1.52) - .015
            for i, y in enumerate(ys):
                t = (y + .015) / .1900
                half, sag = .029 * max(.12, 1 - abs(t) ** 7) ** .5, .0022 * math.exp(-((t + .35) / .4) ** 2)
                rows.append([Vector((x + half * u, y, .6475 + .0135 * v - (sag if v > 0 else 0))) for u, v in ((-.72, -1), (.72, -1), (1, -.45), (1, .35), (.78, .9), (.3, 1), (-.3, 1), (-.78, .9), (-1, .35), (-1, -.45))])
            loft(b, rows, lambda i, k: WOODP if k in (0, 1, 2, 8, 9) else HANDLED if 1 <= i <= 6 or 4 <= k <= 6 and i < 8 else WOODP)
            for y in (-.11, .09):
                screw(b, T3(x, y, .6338) @ Matrix.Rotation(math.pi, 4, "X") @ T3(.018, 0, 0), .0045)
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
