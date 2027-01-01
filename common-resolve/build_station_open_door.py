"""Builds Open Door, the home station of the Common Resolve's people.

    python tools/run_blender.py common-resolve/build_station_open_door.py <out folder> [what ...]

what: whole (the .glb, one node a section), check (views, paths, fields of fire, room for everyone),
keep (saves open_door.blend; from=<that file> then takes pictures without building), or pictures: fore aft upside_down docked bay promenade inside gallery scanner cutaway, or any of these with a number for the samples, such as bay:32.
ship=<file.glb> is the starship that lies in the berths. Labels for cutaway and exploded go to <view>.json.

Stage 1: layout and shape. Meters, +Z up inside, port +X, berth 1 to the bow, -Y. Rooms come from floor-plans/open_door.json.

A door with one armored leaf, grown out of its post. Its builders knew that a station they could close would be closed one day, so they left out the
hinges, and they never built the second post: the lintel and the threshold end in open space, and the leaf has nothing to close against. They armored it
and armed it instead, to shelter whoever lies in the harbor.

The hall where peoples meet, enemies too, stands on the threshold. Crew and families live in the leaf, behind the armor, and see every ship that comes in.
The cargo bay opens through the foot of the post. The reactor hangs below it, where it can be let go, and the sensors stand on the corner far above.
"""
import json
import math
import os
import random
import sys
from collections import defaultdict

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PLAN = json.load(open(f"{ROOT}/floor-plans/open_door.json", encoding="utf8"))
T, rad, cos, sin = math.tau, math.radians, math.cos, math.sin
rnd = random.Random(7)

# ---------------------------------------------------------------- the station in numbers
R, HALL_Z, HALL_H = 34.0, 1.5, 33.5              # the hall: its radius, its middle and half its height
CORE_LOW, CORE_HIGH = -19.5, 21.95               # the hall between these heights never breaks away
TUBE_Z, TUBE_R = 9.4, 4.2                        # each berth is two tubes, at these heights above and below the middle
TRUNK, TIP, REACH = 46.0, 47.6, 6.0              # a berth's fixed tubes end here; its collars lie here, and reach this much farther out
DEEP, EDGE = 17.0, 6.5                           # the leaf's thickness in the middle and at the rim
HUB_R, HUB1, BAY_X = 20.5, 95.4, 55.0            # the cargo bay's round gate, where it ends as drawn, and how far out it then moves
PIER = 108.6                                     # the outer collar
MODULE = 8.4                                     # meters of wall for one family home, or for two cabins

# ---------------------------------------------------------------- materials
# picture set, color, metal, roughness, glow, alpha. "hull" is a plate of cells, fitted to each plate, and "coat" the same paint without joints. "worn" has been in use for a long time
PICTURES = os.environ.get("HULL_PICTURES", HERE)  # hull_*.jpg, coat_*.jpg and cabins.jpg, which hull_pictures.py makes for the ships of the same builders
MATS = {
    "Armor pearl": ("hull", (.56, .58, .60), 0, .44), "Armor pale": ("hull", (.68, .69, .69), 0, .48), "Armor shade": ("hull", (.34, .37, .41), 0, .46),
    "Deep blue": ("hull", (.020, .066, .175), 0, .36), "Dark machinery": ("cast", (.030, .034, .042), 0, .5), "Bronze fittings": ("cast", (.40, .24, .12), .95, .36),
    "Window glass": (None, (.015, .03, .05), 0, .08), "Cabin light": (None, (1, .72, .42), 0, .5, 2.2), "Field light": (None, (.015, .085, 1), 0, .5, 3.0),
    "Engine light": (None, (.10, .30, 1), 0, .5, 3.2), "Heat panels": ("cast", (.20, .020, .008), 0, .6, .45), "Warm composite": ("composite", (.42, .29, .19), 0, .6),
    "Port light": (None, (1, .02, .01), 0, .5, 6), "Starboard light": (None, (.01, 1, .12), 0, .5, 6), "Stern light": (None, (1, 1, 1), 0, .5, 6),
    "Force field": (None, (.05, .2, 1), 0, .3, .12, .10), "Cabin wall": (None, (1, .72, .45), 0, .6, 1.1), "Clear glass": (None, (.03, .05, .07), 0, .04, 0, .22),
    "Approach light": (None, (.78, .90, 1), 0, .5, 5), "Go light": (None, (.10, 1, .30), 0, .5, 5), "Lamp off": (None, (.10, .02, .015), 0, .3),
    "Soil": ("carpet", (.040, .026, .017), 0, .95), "Cloth teal": ("cloth", (.02, .16, .17), 0, .8), "White paint": (None, (.7, .7, .68), 0, .5),
    "Concourse light": (None, (1, .93, .82), 0, .5, 1.5),
    "Armor pearl, older": ("hull worn", (.53, .548, .56), 0, .50), "Armor pearl, newer": ("hull", (.595, .615, .64), 0, .40), "Armor pale, older": ("hull worn", (.65, .657, .65), 0, .54),
    "Deep blue, older": ("hull worn", (.034, .083, .185), 0, .46), "Wear": ("soot", (1, 1, 1), 0, .72),
    "Pearl parts": ("coat", (.56, .58, .60), 0, .44), "Pale parts": ("coat", (.68, .69, .69), 0, .48), "Shade parts": ("coat", (.34, .37, .41), 0, .46), "Blue parts": ("coat", (.020, .066, .175), 0, .36),
    "Gunmetal": ("brushed", (.155, .165, .18), .9, .40), "Hazard paint": ("painted", (.52, .27, .035), 0, .55), "Painted rooms": ("cabins", (1, 1, 1), 0, .7, 1.1), "Painted rooms dark": ("cabins", (.10, .10, .12), 0, .7),
    "Landing pad": ("pad", (.34, .37, .41), 0, .55), "Bronze, worn": ("coat worn", (.36, .22, .115), .95, .42), "Shade, worn": ("coat worn", (.32, .35, .39), 0, .50), "Pale, worn": ("coat worn", (.66, .67, .67), 0, .52)}
PEARL, PALE, SHADE, BLUE, DARK, BRONZE, GLASS, LIT, FIELD, ENGINE, HEAT, WARM, RED, GREEN, WHITE, FORCE, GLOW, CLEAR, LAMP, GO, OFF, SOIL, TEAL, WHITE_PAINT, WORK, \
    PEARL_OLD, PEARL_NEW, PALE_OLD, BLUE_OLD, WEAR, PEARL_P, PALE_P, SHADE_P, BLUE_P, GUN, HAZARD, CABIN, UNLIT, PAD, BRONZE_W, SHADE_W, PALE_W = range(42)
NAMES = list(MATS)
PART = {PEARL: PEARL_P, PALE: PALE_P, SHADE: SHADE_P, BLUE: BLUE_P}             # plates have fitted joints, everything else has plain paint
CELL_M = 1.2                                     # meters of plate between two joints, at about this distance
TILE = {}                                        # material -> how many meters one repeat of its pictures covers


def materials():
    sys.path.insert(0, f"{ROOT}/tools")
    import materials as sets
    out = []
    for i, (name, (pic, color, metal, rough, *more)) in enumerate(MATS.items()):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
        new, link = nt.nodes.new, nt.links.new
        b.inputs["Base Color"].default_value = (*color, 1)
        b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metal, rough
        glow = more[0] if more else 0
        if glow and pic != "cabins":
            b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*color, 1), glow
        if len(more) > 1:
            b.inputs["Alpha"].default_value = more[1]
            m.surface_render_method = "BLENDED"

        def picture(image, space="sRGB", times=1.0):
            t = new("ShaderNodeTexImage")
            t.image = image if not isinstance(image, str) else bpy.data.images.load(f"{PICTURES}/{image}.jpg", check_existing=True)
            t.image.colorspace_settings.name = space
            if times != 1:
                at, by = new("ShaderNodeUVMap"), new("ShaderNodeMapping")
                at.uv_map, by.vector_type = "UVMap", "POINT"
                by.inputs["Scale"].default_value = (times, times, times)
                link(at.outputs["UV"], by.inputs["Vector"]), link(by.outputs["Vector"], t.inputs["Vector"])
            return t.outputs["Color"]

        def tinted(socket):
            x = new("ShaderNodeMix")
            x.data_type, x.blend_type = "RGBA", "MULTIPLY"
            x.inputs["Factor"].default_value, x.inputs[7].default_value = 1, (*color, 1)
            link(socket, x.inputs[6]), link(x.outputs[2], b.inputs["Base Color"])
        kind, _, old = (pic or "").partition(" ")
        if pic == "soot":
            t = new("ShaderNodeTexImage")
            t.image = soot_picture()
            link(t.outputs["Color"], b.inputs["Base Color"]), link(t.outputs["Alpha"], b.inputs["Alpha"])
            m.surface_render_method = "BLENDED"
        elif pic == "cabins":
            if glow:
                b.inputs["Base Color"].default_value, b.inputs["Emission Strength"].default_value = (0, 0, 0, 1), glow
                link(picture("cabins"), b.inputs["Emission Color"])
            else:
                tinted(picture("cabins"))
        elif kind in ("hull", "coat", "pad"):
            fine = "hull" if kind == "hull" else "coat"
            times = 4                                                              # one cell in a picture of 4 x 4 of them, or .6 m of coat in a picture of 2.4 m
            if kind == "pad":
                times = PAD_M / .6
                tinted(picture(pad_picture()))
            elif old:
                tinted(picture(worn_picture(kind), times=.5 if kind == "hull" else 1))
                TILE[i] = 2.4
            elif kind == "hull":
                tinted(picture("hull_color"))
            else:
                times, TILE[i] = 1, .6
            s, k, n = new("ShaderNodeSeparateColor"), new("ShaderNodeMath"), new("ShaderNodeNormalMap")
            k.operation = "MULTIPLY"
            k.inputs[1].default_value = min(1, rough / .48)
            link(picture(f"{fine}_fine_orm", "Non-Color", times), s.inputs[0]), link(s.outputs["Green"], k.inputs[0]), link(k.outputs[0], b.inputs["Roughness"])
            link(picture(f"{fine}_fine_normal", "Non-Color", times), n.inputs["Color"]), link(n.outputs["Normal"], b.inputs["Normal"])
            n.inputs["Strength"].default_value = .25 if metal else .7 if fine == "hull" else .35      # the coat is nearly smooth: any stronger, and the steps of an 8-bit picture show as rings in a highlight
        elif pic:
            sets.dress(m, pic, color, rough, metal)
            TILE[i] = sets.tile(pic)
        out.append(m)
    return out


# ---------------------------------------------------------------- places on the station
def table(rows, x, soft=9.0):
    """Reads a table of (x, values...) at x, with its corners rounded off over soft meters."""
    out = [0.0] * (len(rows[0]) - 1)
    for o in (-1, -.5, 0, .5, 1):
        q = min(max(x + o * soft, rows[0][0]), rows[-1][0])
        i = next(i for i in range(len(rows) - 1) if q <= rows[i + 1][0])
        a, b = rows[i], rows[i + 1]
        t = (q - a[0]) / (b[0] - a[0])
        out = [v + (p + (r - p) * t) / 5 for v, p, r in zip(out, a[1:], b[1:])]
    return out


def rho(z):
    """The hall's radius at a height: a drum with an upright wall and rounded ends."""
    return R * max(0.0, 1 - abs((z - HALL_Z) / HALL_H) ** 5) ** (1 / 5)


def on_hall(az, z, r=R):
    """A place on the hall's skin. az: degrees from the bow, + to port. r: R on the skin, less inside it."""
    q = rho(z) + r - R
    return Vector((q * sin(rad(az)), -q * cos(rad(az)), z))


def hall_out(p):
    """The direction out of the hall's skin at p."""
    k = (rho(p.z + .05) - rho(p.z - .05)) / .1
    return Vector((p.x, p.y, -k * math.hypot(p.x, p.y))).normalized()


def _square():
    """A square with soft corners, in even steps along its edge: 0 at +x, a quarter at +y."""
    q, pts = 2 / 4.2, []
    for i in range(1441):
        a = T * i / 1440
        pts.append((math.copysign(abs(cos(a)) ** q, cos(a)), math.copysign(abs(sin(a)) ** q, sin(a))))
    L = [0]
    for a, b in zip(pts, pts[1:]):
        L.append(L[-1] + math.dist(a, b))
    out, i = [], 0
    for k in range(401):
        d = L[-1] * k / 400
        while L[i + 1] < d and i < 1438:
            i += 1
        t = (d - L[i]) / (L[i + 1] - L[i])
        out.append(tuple(x + (y - x) * t for x, y in zip(pts[i], pts[i + 1])))
    return out


SQ = _square()


def square(u):
    u = u % 1 * 400
    i = min(int(u), 399)
    return tuple(x + (y - x) * (u - i) for x, y in zip(SQ[i], SQ[i + 1]))


# the post runs straight up from the reactor into a heavy head. The lintel is another thing: two great frames that pass through the head
POST_X, HEAD = 122.0, 354.0
#        height, half its width in the plane of the doorway, half its depth
POST = [(-78, 17, 16), (-44, 22, 23), (-22, 28, 29), (26, 28, 29), (88, 24, 26), (212, 21, 24), (256, 21, 24), (268, 26, 28), (338, 26, 28), (HEAD, 22, 24)]
ARMS = [(100, 5.6), (74, 5.0), (49, 4.6), (26, 4.2), (5, 3.8), (-14, 3.5), (-31, 3.2)]      # the lintel's joints over the harbor, and how strong its members are between them
TAIL = [(144, 5.6), (164, 5.0), (182, 4.4)]                                     # it runs on past the post, where the trim water balances the arm
WEB, WATCH = 11.5, Vector((-47, 0, 0))                                          # the frames stand this far apart from the middle. Approach control hangs at the end


def chord(x):
    """The lintel's upper and lower edge: deepest where the post carries it."""
    if x > POST_X:
        q = min(1, max(0, (x - 144) / 38))
        return 338 - 5 * q, 272 + 26 * q ** 1.2
    q = min(1, max(0, (100 - x) / 131))
    return 338 - 7 * q, 270 + 36 * q ** .75


def spine(s):
    """The middle of the post at a height: the place, the way it runs, and the way into the doorway."""
    return Vector((POST_X, 0, s)), Vector((0, 0, 1)), Vector((-1, 0, 0))


def post(u, s):
    """The beam's skin. u goes once round: 0 faces the doorway, .25 aft, .5 away from it, .75 the bow."""
    c, t, n = spine(s)
    w, b = table(POST, s)
    x, y = square(u)
    return c + n * (x * w) + Vector((0, y * b, 0))


def out_of(P, u, v, ref):
    """The direction out of the skin P at (u, v), away from ref."""
    n = (P(u + 2e-3, v) - P(u - 2e-3, v)).cross(P(u, v + .1) - P(u, v - .1)).normalized()
    return n if n.dot(P(u, v) - Vector(ref)) > 0 else -n


#       x, top, bottom, half its depth
SILL = [(-95.4, -4.3, -15.2, 11.5), (-80, -4.5, -17, 14), (-36, -4.9, -24, 21), (36, -4.9, -25, 22), (72, -4.9, -26, 23), (99, -2.0, -34, 27)]


def sill(u, x):
    """The threshold's skin. u goes once round: 0 aft, .25 the top, .5 the bow's side, .75 below."""
    hi, lo, d = table(SILL, x, 7)
    y, z = square(u)
    return Vector((x, y * d, (hi + lo) / 2 + z * (hi - lo) / 2))


def in_sill(p, more=0.0):
    if not -95.4 < p.x < 99:
        return False
    hi, lo, d = table(SILL, p.x, 7)
    return abs(p.y / (d + more)) ** 4.2 + abs((p.z - (hi + lo) / 2) / ((hi - lo) / 2 + more)) ** 4.2 < 1


def in_post(p, more=0.0):
    if not -78 < p.z < HEAD:
        return False
    w, b = table(POST, p.z)
    return abs(p.y / (b + more)) ** 4.2 + abs((p.x - POST_X) / (w + more)) ** 4.2 < 1


# the leaf: t runs from the post to its free edge, 0 to 1, and z is the height. d is the depth, 0 on the homes' side
LEAF_AT, LEAF_W, LEAF_Z, LEAF_H, LEAF_BOW = Vector((124, -17, 0)), 212.0, 121.0, 153.0, 15.0
LEAF_ALONG = Vector((cos(rad(-73)), sin(rad(-73)), 0))
LEAF_OUT = Vector((-LEAF_ALONG.y, LEAF_ALONG.x, 0))
T0 = -.01
REC = 2.4                                        # the homes lie this much behind the frame on the leaf's inner face


def edge_t(z):
    """How far out the leaf goes at this height: straight, with two great rounded corners."""
    v = min(1, abs(z - LEAF_Z) / LEAF_H)
    return min(1.0, .62 + .42 * max(0, 1 - v ** 4) ** .25)


def leaf(t, z, d=0.0):
    return LEAF_AT + LEAF_ALONG * (LEAF_W * t) + leaf_out(t) * d + LEAF_OUT * (LEAF_BOW * 4 * t * (1 - t)) + Vector((0, 0, z))


def leaf_out(t):
    """Out through the armor."""
    k = LEAF_BOW * 4 * (1 - 2 * t) / LEAF_W
    return (LEAF_OUT - LEAF_ALONG * k).normalized()


def deep(t, z):
    """The leaf's thickness: most at the post, least at the rim."""
    q = max(abs(z - LEAF_Z) / LEAF_H, (t / edge_t(z)))
    return EDGE + (DEEP - EDGE) * (1 - min(1, q) ** 5)


def back(t, z):
    return leaf(t, z, deep(t, z))


CORE = "Heart"
TIERS = [-32, 26, 88, 150, 212, 274]             # the bulkhead decks where the leaf comes apart, with a rail on each
RAILS = (26, 150)                                # the strong ones. They divide the leaf into panels, short ones below and tall ones above
TIER_NAMES = ("Foot", "Lower", "Middle", "Upper", "Top")
POST_CUTS = [(-400, "Post_Foot"), (-24, CORE), (26, "Post_Lower"), (88, "Post_Middle"), (150, "Post_Upper"), (212, "Corner")]


def leaf_section(t, z):
    return f"Leaf_{TIER_NAMES[max(0, sum(z > q for q in TIERS[:-1]) - 1)]}_{'Root' if t < .5 else 'Edge'}"


def post_section(s):
    return [n for q, n in POST_CUTS if s >= q][-1]


def sill_section(x):
    return CORE if x > -36 else "Threshold_Tip"


def homes(az, z):
    """Which section a place on the hall belongs to."""
    return "Crown" if z > CORE_HIGH else CORE if z > CORE_LOW else "Foot_Fore" if abs(az) < 90 else "Foot_Aft"


SECTIONS = [CORE, "Crown", "Foot_Fore", "Foot_Aft", "Berth_Aft", "Threshold_Tip", "Pier", "Heel", "Post_Foot", "Post_Lower", "Post_Middle", "Post_Upper", "Corner", "Lintel_Root", "Lintel_Tip", "Sensors", "Reactor_Mast", "Reactor_Head"] \
    + [f"Leaf_{t}_{b}" for t in TIER_NAMES for b in ("Root", "Edge")]
ID = {s: f"Section_{i + 1:02d}_{s}" for i, s in enumerate(SECTIONS)}
JOIN = {}                                        # after a speed test, two names here build as one section

GEO = defaultdict(lambda: ([], [], [], []))      # (section, node) -> points, faces, materials, picture places of each face
NODES = {}                                       # movable node -> section, pivot, and its place and turn when it has moved
SHAPES = {}                                      # a part that is used many times -> its points, faces, materials and picture places, built once at the origin
USES = []                                        # section, name of the node, the part, and where it stands
MARKS = []                                       # name, place, direction, section, or the node it rides on
ROOMS = {r["id"]: r for r in PLAN["rooms"]}
FLOOR = {d["id"]: d["floor"] for d in PLAN["decks"]}


def moved(build, M):
    """Builds something as if it stood at the origin, then puts it where M says."""
    global GEO
    keep, GEO = GEO, defaultdict(lambda: ([], [], [], []))
    marks, nodes, uses = len(MARKS), set(NODES), len(USES)
    build()
    made, GEO = GEO, keep
    for key, (v, f, m, uv) in made.items():
        add(key, [M @ Vector(p) for p in v], f, m, uv)
    USES[uses:] = [(s, n, k, M @ at) for s, n, k, at in USES[uses:]]
    turn = M.to_3x3()
    MARKS[marks:] = [(n, M @ p, (turn @ d).normalized(), s) for n, p, d, s in MARKS[marks:]]
    q0 = M.to_quaternion()
    for n in set(NODES) - nodes:
        o = NODES[n]
        o["pivot"] = M @ o["pivot"]
        for k in ("moved", "rest"):
            if o.get(k):
                at, q = o[k]
                o[k] = (M @ at, q0 @ q @ q0.inverted() if q else None)


def add(key, V, F, M, UV=None):
    """UV: for each face the picture places of its corners, or None where the pictures are simply laid on in meters."""
    key = (key, "") if isinstance(key, str) else key
    v, f, m, uv = GEO[(JOIN.get(key[0], key[0]), key[1])]
    n = len(v)
    v += [tuple(p) for p in V]
    f += [[i + n for i in q] for q in F]
    UV = UV or [None] * len(F)
    m += [a if w else PART.get(a, a) for a, w in zip(M if isinstance(M, list) else [M] * len(F), UV)]
    uv += UV


def shared(sec, kind, M, build):
    """A part that the station has many of. Its shape is stored once; each use is a node of its own, <kind>_nnn."""
    global GEO
    if kind not in SHAPES:
        keep, GEO = GEO, defaultdict(lambda: ([], [], [], []))
        build((sec, ""))
        (SHAPES[kind],), GEO = GEO.values(), keep
    USES.append((sec, f"{kind}_{sum(u[2] == kind for u in USES) + 1:03d}", kind, M))


def parts():
    """Everything there is: (section, node), points, faces, materials."""
    for (sec, node), (v, f, m, _) in GEO.items():
        yield (sec, node), v, f, m
    for sec, node, kind, M in USES:
        v, f, m, _ = SHAPES[kind]
        yield (sec, node), [tuple(M @ Vector(p)) for p in v], f, m


def mark(name, at, out, sec):
    MARKS.append((name, Vector(at), Vector(out).normalized(), sec))


def solid(key, loops, mats, cap=True):
    """A closed body through loops of equal length. mats: one, or one for each band."""
    n, V, F, M = len(loops[0]), [p for l in loops for p in l], [], []
    for k in range(len(loops) - 1):
        for i in range(n):
            j = (i + 1) % n
            F.append([k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i])
            M.append(mats[k] if isinstance(mats, (list, tuple)) else mats)
    if cap:
        F += [list(range(n))[::-1], [len(V) - n + i for i in range(n)]]
        M += [mats[0], mats[-1]] if isinstance(mats, (list, tuple)) else [mats] * 2
    o = Vector(V[0])
    vol = sum((Vector(V[q[0]]) - o).dot((Vector(V[q[i]]) - o).cross(Vector(V[q[i + 1]]) - o)) for q in F for i in range(1, len(q) - 1))
    add(key, V, F if vol > 0 else [q[::-1] for q in F], M)


def frame(at, z, x=(0, -1, 0)):
    """Axes at a point: Z along z, X as near to x as it can be."""
    z = Vector(z).normalized()
    x = Vector(x) - z * z.dot(Vector(x))
    if x.length < 1e-3:
        x = z.orthogonal()
    x.normalize()
    m = Matrix((x, z.cross(x), z)).transposed().to_4x4()
    m.translation = Vector(at)
    return m


def rev(key, prof, M, mats, seg=32, part=(0, 1)):
    """Turns (radius, height) round the Z axis of M. The profile runs up the outside and in over the top."""
    full = part == (0, 1)
    n = seg if full else seg + 1
    V = [M @ Vector((r * cos(a), r * sin(a), h)) for a in (T * (part[0] + (part[1] - part[0]) * s / seg) for s in range(n)) for r, h in prof]
    k, F, Q = len(prof), [], []
    for s in range(seg):
        for i in range(k - 1):
            a, b = s * k, (s + 1) % n * k
            q = [a + i, b + i, b + i + 1, a + i + 1]
            if prof[i][0] < 1e-6:
                q.remove(b + i)
            elif prof[i + 1][0] < 1e-6:
                q.remove(b + i + 1)
            F.append(q)
            Q.append(mats[i] if isinstance(mats, (list, tuple)) else mats)
    add(key, V, F, Q)


def rod(key, a, b, r, mat, seg=16, end=None):
    a, b = Vector(a), Vector(b)
    L, r1, c = (b - a).length, r if end is None else end, min(r * .18, .12)
    rev(key, [(0, 0), (r - c, 0), (r, c), (r1, L - c), (r1 - c, L), (0, L)], frame(a, b - a), mat, seg)


def block(key, M, w, d, h, mat, c=.08, r=.3, k=None):
    """A rounded box standing on the XY plane of M, w by d, h tall, with bevels c and corners r."""
    k = k or (1 if r <= .15 else 2 if r <= .25 else 4)                                 # a corner takes as many steps as its size shows

    def loop(i, z):
        W, D, q = w / 2 - i, d / 2 - i, max(r - i, .02)
        return [M @ Vector((sx * (W - q) + q * cos(a), sy * (D - q) + q * sin(a), z))
                for sx, sy, a0 in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)) for a in (T / 4 * (a0 + t / k) for t in range(k + 1))]
    solid(key, [loop(c, 0), loop(0, c), loop(0, h - c), loop(c, h)], mat)


def plate(key, P, us, vs, mat, ref, holes=(), gap=.05, deep=.30, step=1.5, flange=True, trim=None, edge=.07, lay=0.0, skip=None, reveal=.34, slack=.010, worn=0.0):
    """One hull plate on the surface P(u, v), with a beveled edge, its own sides and a dark strip under the joint to the next one.

    holes: (u0, u1, v0, v1, kind): a window ("lit", "dark", "open") or "bare". The plate has a real opening there. worn: how much likelier than elsewhere it is an old one.
    """
    um, vm, e = (us[0] + us[1]) / 2, (vs[0] + vs[1]) / 2, 1e-4
    dice = random.Random("{:.1f} {:.1f} {:.1f}".format(*P(um, vm)))
    age = dice.random() ** (1 + worn)                                              # plates are replaced one at a time, so they aren't equally old
    mat = {PEARL: PEARL_OLD if age < .22 else PEARL_NEW if age > .88 else PEARL, PALE: PALE_OLD if age < .22 else PALE, BLUE: BLUE_OLD if age < .22 else BLUE}.get(mat, mat)

    eu, ev = (us[1] - us[0]) * e, (vs[1] - vs[0]) * e
    lu, lv = (P(um + eu, vm) - P(um - eu, vm)).length / (2 * eu), (P(um, vm + ev) - P(um, vm - ev)).length / (2 * ev)
    sign = [1]
    cu, cv, ou, ov = max(1, round((us[1] - us[0]) * lu / CELL_M)), max(1, round((vs[1] - vs[0]) * lv / CELL_M)), dice.randrange(8), dice.randrange(8)
    place = lambda u, v: ((ou + cu * (u - us[0]) / (us[1] - us[0])) / 4, (ov + cv * (v - vs[0]) / (vs[1] - vs[0])) / 4)     # noqa: E731  whole cells, so that joints and fasteners end at its edges

    def N(u, v):
        n = (P(u + eu, v) - P(u - eu, v)).cross(P(u, v + ev) - P(u, v - ev))
        return n.normalized() * sign[0]
    if N(um, vm).dot(P(um, vm) - Vector(ref)) < 0:
        sign[0] = -1

    def steps(a, b, l, at):
        """As many steps as the curve needs to stay within slack of it, and no longer ones than step where skip cuts a piece out."""
        most = max(1, math.ceil((b - a) * l / step))
        if skip and any(skip(P(us[0] + (us[1] - us[0]) * i / 6, vs[0] + (vs[1] - vs[0]) * j / 6)) for i in range(7) for j in range(7)):
            return most
        for n in range(1, most):
            x = [a + (b - a) * i / (4 * n) for i in range(4 * n + 1)]
            if all((at(x[i + k], w) - at(x[i], w).lerp(at(x[i + 4], w), k / 4)).length < slack for w in (0, .5, 1) for i in range(0, 4 * n, 4) for k in (1, 2, 3)):
                return n
        return most

    def lines(a, b, l, marks, at):
        g, c = gap / l, edge / l
        n = steps(a, b, l, at)
        inner = [a + g + c + (b - a - 2 * g - 2 * c) * i / n for i in range(n + 1)]
        keep = [x for x in inner[1:-1] if all(abs(x - m) * l > .12 for m in marks)]
        return [a + g] + sorted([inner[0], inner[-1], *keep, *marks]) + [b - g]
    def plain(L, marks):
        """The lines that don't come from a window: the sides of the plate need no others."""
        return [i for i, x in enumerate(L) if x not in marks]
    U = lines(*us, lu, sorted({x for h in holes for x in h[:2]}), lambda x, w: P(x, vs[0] + (vs[1] - vs[0]) * w))
    W = lines(*vs, lv, sorted({x for h in holes for x in h[2:4]}), lambda x, w: P(us[0] + (us[1] - us[0]) * w, x))
    nu, nv = len(U), len(W)
    V = [P(u, v) + N(u, v) * (lay - (edge * .7 if i in (0, nu - 1) or j in (0, nv - 1) else 0)) for i, u in enumerate(U) for j, v in enumerate(W)]
    F, M, Q = [], [], []
    spot = [place(u, v) for u in U for v in W]

    def quad(a, b, c, d, m, uv=None):
        F.append([a, b, c, d] if sign[0] > 0 else [d, c, b, a])
        M.append(m)
        Q.append(uv and (uv if sign[0] > 0 else uv[::-1]))
    for i in range(nu - 1):
        for j in range(nv - 1):
            u, v = (U[i] + U[i + 1]) / 2, (W[j] + W[j + 1]) / 2
            if not any(h[0] < u < h[1] and h[2] < v < h[3] for h in holes) and not (skip and skip(P(u, v))):
                k = (i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1)
                quad(*k, mat, [spot[x] for x in k])
    A, B = plain(U, {x for h in holes for x in h[:2]}), plain(W, {x for h in holes for x in h[2:4]})
    rim = [(i, 0) for i in A] + [(nu - 1, j) for j in B[1:]] + [(i, nv - 1) for i in A[-2::-1]] + [(0, j) for j in B[-2:0:-1]]
    b0 = len(V)
    for i, j in rim:
        V.append(P(U[i], W[j]) + N(U[i], W[j]) * (lay - deep))
    b1 = len(V)
    if flange:
        for i, j in rim:
            u = U[i] + (-2 * gap / lu if i == 0 else 2 * gap / lu if i == nu - 1 else 0)
            v = W[j] + (-2 * gap / lv if j == 0 else 2 * gap / lv if j == nv - 1 else 0)
            V.append(P(u, v) + N(U[i], W[j]) * (lay - deep))
    for k, (i, j) in enumerate(rim):
        q = (k + 1) % len(rim)
        if skip and skip(P(U[i], W[j])):
            continue
        quad(b0 + k, b0 + q, rim[q][0] * nv + rim[q][1], i * nv + j, DARK)
        if flange:
            quad(b1 + k, b1 + q, b0 + q, b0 + k, DARK)
    for u0, u1, v0, v1, kind in holes:
        frame_mat, w, proud = trim or (SHADE, .07, .035)
        ring = lambda o, h: [P(u, v) + N(u, v) * (lay + h) for u, v in ((u0 - o / lu, v0 - o / lv), (u1 + o / lu, v0 - o / lv), (u1 + o / lu, v1 + o / lv), (u0 - o / lu, v1 + o / lv))]   # noqa: E731,B023
        levels = [(w, -.03), (w, proud), (0, proud), (0, -reveal)] + ([(w + .01, -reveal)] if reveal < .3 else [])      # slim frames are seen from inside too
        for (o0, h0), (o1, h1) in zip(levels, levels[1:]):
            n = len(V)
            V += ring(o0, h0) + ring(o1, h1)
            for k in range(4):
                uv = None
                if h0 == h1:                     # the front of the frame shows the edge of a plate, where the fasteners are
                    x, y = (V[n + (k + 1) % 4] - V[n + k]).length / CELL_M / 4, [max(.012, .045 - w / 2) / CELL_M / 4, (.045 + w / 2) / CELL_M / 4]
                    uv = [(0, y[0]), (x, y[0]), (x - w / CELL_M / 4, y[1]), (w / CELL_M / 4, y[1])]
                quad(n + k, n + (k + 1) % 4, n + 4 + (k + 1) % 4, n + 4 + k, frame_mat, uv)
        if kind != "bare":                       # rounded corners, for eyes that are near
            q, p3 = .07, lambda a, b, h: P(a, b) + N(a, b) * (lay + h)             # noqa: E731
            X, Y = [], []
            for a0, b0_, su, sv in ((u0, v0, 1, 1), (u1, v0, -1, 1), (u1, v1, -1, -1), (u0, v1, 1, -1)):
                arc = [(a0 + su * q * (1 - cos(t)) / lu, b0_ + sv * q * (1 - sin(t)) / lv) for t in (0, T / 12, T / 6, T / 4)]
                n = len(X)
                X += [p3(a0, b0_, proud)] + [p3(a, b, proud) for a, b in arc] + [p3(a, b, proud) for a, b in arc] + [p3(a, b, -reveal / 2) for a, b in arc]
                for i in range(3):
                    for f in ([n, n + 2 + i, n + 1 + i], [n + 5 + i, n + 6 + i, n + 10 + i, n + 9 + i]):
                        Y.append(f if su * sv * sign[0] > 0 else f[::-1])
            spot_ = ((.110, .110), (.118, .110), (.118, .118), (.110, .118))       # plain metal, between the joints of the picture
            add(small(key), X, Y, frame_mat, [list(spot_[:len(f)]) for f in Y])
        if kind != "bare":
            n = len(V)
            V += ring(0, -reveal / 2)
            quad(n, n + 1, n + 2, n + 3, {"lit": LIT, "dark": GLASS, "open": CLEAR}[kind])
    add(key, V, F, M, Q)


def panel(key, M, pts, mat, deep=.3, gap=.05, edge=.07):
    """A flat hull plate from a convex outline in the XY plane of M, with beveled edges, and its own sides going down."""
    mid = sum((Vector(p) for p in pts), Vector((0, 0))) / len(pts)

    def ring(inset, h):
        out = []
        n = len(pts)
        for i in range(n):                       # each side moves in by the same distance
            a, b, c = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
            u, v = (b - a).normalized(), (c - b).normalized()
            p, q = Vector((-u.y, u.x)), Vector((-v.y, v.x))
            if p.dot(mid - b) < 0:
                p, q = -p, -q
            k = (p + q).normalized()
            out.append(M @ Vector((*(b + k * (inset / max(.35, k.dot(p)))), h)))
        return out
    top, back = ring(gap + edge, 0), ring(0, -deep - .02)
    add(key, back, [list(range(len(back)))], DARK)
    solid(key, [ring(gap, -deep), ring(gap, -edge), top], [DARK, mat], cap=False)
    xs, ys = zip(*pts)
    cells_ = [max(1, round((max(q) - min(q)) / CELL_M)) / 4 / max(1e-6, max(q) - min(q)) for q in (xs, ys)]
    I, n = M.inverted(), len(top)
    uv = [((p.x - min(xs)) * cells_[0], (p.y - min(ys)) * cells_[1]) for p in (I @ q for q in top)]
    f = list(range(n))
    if (top[1] - top[0]).cross(top[2] - top[1]).dot(M.to_3x3() @ Vector((0, 0, 1))) < 0:
        f, uv = f[::-1], uv[::-1]
    add(key, top, [f], mat, [uv])


def clip(poly, x0, x1, y0, y1):
    """A convex outline cut to a rectangle."""
    for axis, at, keep in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
        out = []
        for p, q in zip(poly, poly[1:] + poly[:1]):
            a, b = (p[axis] - at) * keep, (q[axis] - at) * keep
            if a >= 0:
                out.append(p)
            if a * b < 0:
                t = a / (a - b)
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        poly = out
        if not poly:
            return []
    out = []
    for p in poly:
        if not out or math.dist(p, out[-1]) > .08:
            out.append(p)
    return out if len(out) > 2 and math.dist(out[0], out[-1]) > .08 else out[:-1]


def disc(r, n=48):
    return [(r * cos(T * (i + .5) / n), r * sin(T * (i + .5) / n)) for i in range(n)]


def beam(key, pts, outs, w, h, mat, c=.12, sink=.25):
    """A raised bar along a surface: points on it and the directions out of it there. w across, h proud."""
    loops = []
    for i, (p, n) in enumerate(zip(pts, outs)):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = t.cross(n).normalized()
        loops.append([p + u * x + n * y for x, y in ((-w / 2, -sink), (w / 2, -sink), (w / 2, h - c), (w / 2 - c, h), (-w / 2 + c, h), (-w / 2, h - c))])
    solid(key, loops, mat)


def beam_round(key, pts, r, mat, seg=10):
    """A pipe along a run of points."""
    loops = []
    for i, p in enumerate(pts):
        M = frame(p, pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)])
        loops.append([M @ Vector((r * cos(T * k / seg), r * sin(T * k / seg), 0)) for k in range(seg)])
    solid(key, loops, mat)


# ---------------------------------------------------------------- what a gloved hand finds: bolts, grips, signs, rails
NEAR_M = 100                                     # meters. From farther away these things are thinner than a pixel, and a game leaves them out


def small(key):
    """Where small things go: a part of their own, Near_<section or moving part>, that a game shows only to whoever is near."""
    sec, name = (key, "") if isinstance(key, str) else key
    return sec, name if name.startswith("Near_") else "Near_" + name


def pipe(key, a, b, r, mat, seg=10):
    """A bar whose ends are inside something else, so it needs none."""
    a, b = Vector(a), Vector(b)
    rev(key, [(r, 0), (r, (b - a).length)], frame(a, b - a), mat, seg)


def bolt(key, M, r=.02, mat=None):
    """A hexagon bolt on a washer. r: half as wide as its head."""
    mat = GUN if mat is None else mat
    if r >= .03:
        rev(key, [(1.6 * r, -.004), (1.6 * r, .010), (.85 * r, .010)], M, mat, 16)
    V = [M @ Vector((r * cos(T / 6 * i), r * sin(T / 6 * i), z)) for z in (-.004, max(.7 * r, .0076)) for i in range(6)]
    add(key, V, [[i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i] for i in range(6)] + [list(range(6, 12))], mat)


def grip(key, p, q, out, h=.10, r=.019, mat=None):
    """A bar to hold on to, on two posts with bolted feet. p, q: its ends on the surface, h clear of it: room for a glove."""
    p, q, out = Vector(p), Vector(q), Vector(out).normalized()
    along = (q - p).normalized()
    up = out * h
    rod(key, p + up - along * .035, q + up + along * .035, r, HAZARD if mat is None else mat, 16)
    for e in (p, q):
        pipe(key, e, e + up, r * .8, GUN)
        rev(key, [(.045, -.004), (.045, .009), (.040, .014), (r * .7, .014)], frame(e, out, along), GUN, 20)
        for s in (-1, 1):
            bolt(key, frame(e + out * .014 + along.cross(out) * s * .032, out, along), .008)


def eye(key, at, out, along, mat=None):
    """A tether point: a steel ring that stands in a foot, wide enough for a suit's hook."""
    at, out, along = Vector(at), Vector(out).normalized(), Vector(along).normalized()
    rev(key, [(.034, -.004), (.018, .034), (0, .034)], frame(at, out, along), GUN, 10)
    M, n, k, R_, r = frame(at + out * .062, along.cross(out), out), 12, 5, .040, .0075
    V = [M @ Vector(((R_ + r * cos(T * i / k)) * cos(a), (R_ + r * cos(T * i / k)) * sin(a), r * sin(T * i / k))) for a in (rad(155 * (2 * q / n - 1)) for q in range(n + 1)) for i in range(k)]
    add(key, V, [[q * k + i, (q + 1) * k + i, (q + 1) * k + (i + 1) % k, q * k + (i + 1) % k] for q in range(n) for i in range(k)], BRONZE if mat is None else mat)         # open where the foot hides it


def sign(key, M, words, size=.05, mat=None):
    """A small plate with four screws. M: Z out of the surface, X the way one reads. A | starts a new line."""
    lines = words.split("|")
    h = size * (1.45 * len(lines) + .75)
    w = max(text(key, M @ Matrix.Translation((0, ((len(lines) - 1) / 2 - i) * 1.45 * size, .008)), t, size, WHITE_PAINT, flat=.0076) for i, t in enumerate(lines)) + size * .9 + .05
    block(key, M @ Matrix.Translation((0, 0, -.012)), w, h, .020, BLUE if mat is None else mat, .003, .02)
    for x in (-1, 1):
        for y in (-1, 1):
            bolt(key, M @ Matrix.Translation((x * (w / 2 - .016), y * (h / 2 - .016), .008)), .006, BRONZE)


def upright(p, out):
    """Axes on a surface for something to read: X to the right, Y up, as somebody sees it who stands in front."""
    out = Vector(out).normalized()
    right = Vector((0, 0, 1)).cross(out)
    return frame(p, out, right if right.length > .1 else Vector((1, 0, 0)))


def rail(key, pts, outs, lift=.16, step=1.6):
    """A handrail for spacewalks: a bar that a glove closes round, on posts with a foot."""
    key = small(key)
    path = [p + n * lift for p, n in zip(pts, outs)]
    for a, b in zip(path, path[1:]):
        d = (b - a).normalized() * .012                                            # bars run into each other where the rail bends
        pipe(key, a - d, b + d, .024, BRONZE)
    for a, b, na, nb in zip(path, path[1:], outs, outs[1:]):
        n = max(1, round((b - a).length / step))
        for i in range(n):
            p, o = a.lerp(b, i / n), na.lerp(nb, i / n).normalized()
            pipe(key, p - o * (lift + .05), p, .018, GUN, 8)
            if lift < .45:                                                         # where it stands on the hull itself, and not on the edge of a beam
                rev(key, [(.060, -.006), (.060, .012), (.050, .018), (.014, .018)], frame(p - o * lift, o), GUN, 12)


def mover(name, sec, pivot, clip="", parent=None, steps=None):
    """A part that can move. steps: (frame, how far from its place) for a clip that does more than one thing."""
    at = Vector(pivot)
    NODES[name] = dict(sec=sec, pivot=at, moved=(at + steps[-1][1] if steps else at, None), rest=(at, None), clip=clip, parent=parent, steps=steps)
    return sec, name


def port(K, n, at, out):
    """A medium collar whose door carries the small one. at is .95 m behind its face."""
    M = frame(at, out, (0, 0, 1))
    sec = K if isinstance(K, str) else K[0]
    rev(K, [(2.35, -.3), (2.35, .45), (2.5, .5), (2.5, .85), (2.42, .92), (2.05, .92), (2.0, .85), (2.0, .6)], M, [PALE, BRONZE_W, BRONZE_W, BRONZE_W, SHADE_W, DARK, DARK], 72)
    rev(K, [(2.0, .6), (1.3, .6), (1.2, .68), (1.2, .85), (1.15, .9), (.82, .9), (.8, .85), (.8, .56), (1.0, .56), (1.0, -.5), (2.3, -.5)], M, [PALE_W, BRONZE_W, BRONZE_W, BRONZE_W, SHADE_W, DARK, DARK, GUN, GUN, SHADE], 64)
    out = M.to_3x3() @ Vector((0, 0, 1))
    H = mover(f"PortHatch_{n:02d}", sec, M @ Vector((0, 0, .7)), parent=None if isinstance(K, str) else K[1])      # the small port's own door, which a game opens once a ship has docked
    rev(H, [(0, .50), (.56, .50), (.60, .46), (.70, .46), (.74, .50), (.79, .52), (.79, .74), (.66, .80), (0, .80)], M, [PALE, GUN, GUN, GUN, SHADE, GUN, GUN, PALE], 48)
    d_, c = small(H), small(K)
    right = Vector((0, 0, 1)).cross(out)
    face_ = lambda up, side, h: frame(M @ Vector((up, 0, h)) + right * side, out, right)                           # noqa: E731
    for s in (-1, 1):
        grip(d_, M @ Vector((-.25, s * .24, .80)), M @ Vector((.25, s * .24, .80)), out, .085)
        grip(d_, M @ Vector((-.2, s * .42, .50)), M @ Vector((.2, s * .42, .50)), -out, .09)                       # inside: a bar on either side to hold on to
    sign(d_, face_(.44, 0, .80), f"PORT {n}", .055)
    sign(d_, face_(-.44, 0, .80), "CHECK PRESSURE|BEFORE OPENING", .030)
    for k in range(16):
        a = T / 16 * (k + .5)
        bolt(d_, M @ Matrix.Translation((.585 * cos(a), .585 * sin(a), .80)), .013)
    A = M @ Matrix.Translation((.44, 0, 0))
    for q, tag, m in ((0, "Safe", GO), (1, "Unsafe", OFF)):                        # green: there is air on the other side. Red: there is none
        rev(mover(f"Port_{n:02d}_Light_{tag}", sec, A @ Vector((0, 0, .46)), parent=H[1]), [(0, .440 - .012 * q), (.035, .450 - .012 * q), (.055, .468 - .012 * q)], A, m, 24)
    rev(H, [(.055, .46), (.055, .42), (.085, .42), (.095, .435), (.095, .51)], A, GUN, 28)
    for q, r, h, s in ((24, 2.235, .92, .042), (18, .99, .90, .028)):
        for k in range(q):
            a = T / q * (k + .5)
            bolt(c, M @ Matrix.Translation((r * cos(a), r * sin(a), h)), s, BRONZE)
    for k in range(4):                                                             # marks that two ships line up, and a grip and a tether ring beside each
        a = T / 4 * (k + .5)
        B = M @ Matrix.Rotation(a, 4, "Z")
        block(c, B @ Matrix.Translation((1.84, 0, .59)), .24, .07, .018, HAZARD, .003, .01)
        grip(c, B @ Vector((1.55, -.24, .6)), B @ Vector((1.55, .24, .6)), out, .09)
        eye(c, B @ Vector((1.55, .40, .6)), out, B.to_3x3() @ Vector((0, 1, 0)))
    sign(c, face_(1.68, 0, .6), f"DOCKING PORT {n}", .075)
    sign(c, face_(-1.68, 0, .6), "STAND CLEAR WHILE THE PORT MOVES", .045)
    mark(f"Port_{n:02d}", M @ Vector((0, 0, .95)), out, K)
    mark(f"PortMedium_{n:02d}", M @ Vector((0, 0, .97)), out, K)


def emitter(sec, n, at, out, aim, z=1.0):
    """A beam emitter: a low turret, no bigger than it has to be."""
    M = frame(at, out, aim) @ Matrix.Scale(z, 4)
    rev(sec, [(1.75, -.3), (1.75, .2), (1.6, .35), (1.35, .35)], M, SHADE, 40)
    K = (sec, f"Turret_{n:02d}")
    rev(K, [(1.35, .2), (1.35, .6), (1.28, .95), (1.02, 1.28), (.6, 1.48), (0, 1.55)], M, [BRONZE, PEARL, PEARL, PEARL, PEARL], 40)
    a, d = M @ Vector((.5, 0, .85)), (M.to_3x3() @ Vector((1, 0, .25))).normalized()
    rod(K, a, a + d * 1.15 * z, .42 * z, DARK, 20, .34 * z)
    rev(K, [(.36, 0), (.46, .05), (.46, .22), (.36, .27), (.26, .2), (0, .2)], frame(a + d * 1.1 * z, d) @ Matrix.Scale(z, 4), [BRONZE, BRONZE, BRONZE, BRONZE, FIELD], 24)
    down = Vector(at) - Vector(out).normalized() * 1.12 * z                     # stowed, only a low dome shows. Weapons_Deploy raises it
    NODES[K[1]] = dict(sec=sec, pivot=Vector(at), moved=(Vector(at), None), rest=(down, None), clip="Weapons_Deploy")
    mark(f"Muzzle_{n:02d}", a + d * 1.5 * z, d, sec)


def lamp(sec, at, out, mat):
    M = frame(at, out)
    rev(sec, [(.42, -.05), (.42, .1), (.3, .16)], M, SHADE, 20)
    rev(sec, [(.3, .1), (.28, .25), (.16, .36), (0, .4)], M, mat, 20)


def node_light(sec, at, out):
    """A shield emitter."""
    M = frame(at, out)
    rev(sec, [(.95, -.15), (.95, .18), (.8, .32), (.62, .32), (.55, .2)], M, [SHADE, BRONZE, BRONZE, DARK], 32)
    rev(sec, [(.55, .15), (.5, .3), (.3, .42), (0, .46)], M, FIELD, 32)


def hatch(sec, n, p, d):
    """A lifeboat's hatch."""
    def build(K):
        I = Matrix.Scale(1.3, 4)
        rev(K, [(1.85, -.2), (1.85, .1), (1.7, .2), (1.5, .2), (1.46, .08)], I, [BRONZE, BRONZE, BRONZE, DARK], 64)
        rev(K, [(1.46, .02), (1.4, .16), (.9, .24), (0, .27)], I, [PALE, PALE, PALE], 64)
        block(K, I @ Matrix.Translation((0, 0, .17)), 2.0, .34, .12, BLUE, .03, .1)
        for k in range(16):
            bolt(K, I @ Matrix.Rotation(T / 16 * k, 4, "Z") @ Matrix.Translation((1.60, 0, .2)), .035, BRONZE)
    M = frame(p, d, (0, 0, 1))
    shared(sec, "LifeboatHatch", M, build)
    F = upright(p, d)
    block(small(sec), F @ Matrix.Translation((0, -2.75, -.10)), 1.5, .42, .185, SHADE, .006, .04)
    sign(small(sec), F @ Matrix.Translation((0, -2.75, .095)), f"LIFEBOAT {n}|STAND CLEAR", .11)
    mark(f"Escape_{n:02d}", M @ Vector((0, 0, .52)), d, sec)


def thruster(sec, n, at, d):
    rev(sec, [(.30, -.3), (.42, .1), (.62, .75), (.56, .75), (.34, .1), (0, .05)], frame(at, d), [DARK, BRONZE, BRONZE, DARK, DARK], 24)
    mark(f"RCS_{n:02d}", at + d * .75, d, sec)


def text(key, M, words, size, mat, lay=None, flat=None):
    """Raised letters that grow out of the surface under them. size is their height. lay(x, y, height): the place on a curved surface, instead of M. flat: no body, only the letters, this far above M."""
    c = bpy.data.curves.new("words", "FONT")
    c.body, c.size, c.align_x, c.align_y, c.extrude = words, size * 1.37, "CENTER", "CENTER", 0 if flat else .03 if lay else .02
    c.resolution_u = 2 if flat else 4 if size < 1.5 else 6
    o = bpy.data.objects.new("words", c)
    bpy.context.collection.objects.link(o)
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    add(key, [lay(v.co.x, v.co.y, v.co.z + .02) if lay else M @ (v.co + Vector((0, 0, flat or .01))) for v in me.vertices], [list(p.vertices) for p in me.polygons], mat)
    wide = max((v.co.x for v in me.vertices), default=0) * 2
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(me)
    return wide


# ---------------------------------------------------------------- tubes
class Road:
    """One tube: where it starts on the hall and the way it runs. side is the direction, one of +-X and +-Y."""

    def __init__(self, way, z):
        self.way, self.z = Vector(way), z
        self.across = Vector((0, 0, 1)).cross(self.way)

    def at(self, along, a, r):
        """a in degrees round the tube, 0 sideways and 90 up."""
        return self.way * along + self.across * (r * cos(rad(a))) + Vector((0, 0, self.z + r * sin(rad(a))))

    def start(self, a, r):
        """Where the tube's wall meets the hall."""
        x, z = r * cos(rad(a)), self.z + r * sin(rad(a))
        return math.sqrt(rho(z) ** 2 - x * x)


def flare(sec, road, r0=5.0, high=2.6):
    """The hall's skin gathers into a tube, as a branch leaves a trunk."""
    n, loops = 48, []
    for t, lift in ((0, -.35), (0, .12), (.12, .2), (.35, .9), (.65, 1.9), (1, high)):
        r = TUBE_R + .12 + (r0 - TUBE_R - .12) * (1 - t) ** 2
        loops.append([road.at(road.start(360 * k / n, r) * (1 - min(1, t * 1.2)) + rho(road.z) * min(1, t * 1.2) + lift, 360 * k / n, r) for k in range(n)])
    solid(sec, loops, [BRONZE, BRONZE, PEARL, PEARL, PEARL], cap=False)


def tube(sec, road, x0, x1, windows, mats=(PEARL, PALE), r=TUBE_R, step=4.6):
    """Hull plates round a tube from x0 to x1 along it. Windows at eye height on both sides, where people walk."""
    n = max(1, round((x1 - x0) / step))
    for i in range(n):
        a0, a1 = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        for k in range(8):
            c = 45 * k
            holes = []
            if windows and k in (0, 4):
                e, per = .32, 57.2958 / r
                mid = (a0 + a1) / 2
                for o in (-.95, .95):
                    lo, hi = sorted((c + (e - .48) * per * (1 if k == 0 else -1), c + (e + .48) * per * (1 if k == 0 else -1)))
                    holes.append((mid + o - .75, mid + o + .75, lo, hi, GLASSES(True)))
            plate(sec, lambda u, v: road.at(u, v, r), (a0, a1), (c - 22.5, c + 22.5), BLUE if k in (2, 6) and mats[0] == PEARL else mats[k % 2], road.at((a0 + a1) / 2, 0, 0), holes, step=1.9)
    for x in (x0, x1):
        hoop(sec, road, x, r)


def hoop(sec, road, x, r, mat=None, w=.5):
    M = frame(road.at(x, 0, 0), road.way, (0, 0, 1))
    rev(sec, [(r - .1, -w), (r + .16, -w * .8), (r + .22, 0), (r + .16, w * .8), (r - .1, w)], M, BRONZE if mat is None else mat, 48)


GLASSES = lambda lit: "open" if lit and INSIDE else "lit" if lit else "dark"   # noqa: E731
INSIDE = True
WAYS = {"fore": Vector((0, -1, 0)), "aft": Vector((0, 1, 0)), "port": Vector((1, 0, 0)), "starboard": Vector((-1, 0, 0))}


# ---------------------------------------------------------------- the hall
# rows of plates: the two heights, what is behind them, and the color
ROWS = [(-28.6, -25.8, "", 1), (-25.8, -22.6, "cabins", 0), (-22.6, -19.4, "cabins", 0), (-19.4, -16.2, "cabins", 0), (-16.2, -13.2, "", 1), (-13.2, -10.8, "", 0),
        (-10.8, -6.9, "Deck_04", 0), (-6.9, -4.4, "", 0), (-4.4, -1.9, "", 2), (-1.9, 7.4, "promenade", 0), (7.4, 8.1, "", 2), (8.1, 12.4, "Deck_02", 0), (12.4, 14.6, "", 0), (14.6, 17.6, "", 2),
        (17.6, 21.9, "Deck_01", 0), (21.9, 25.2, "cabins", 0), (25.2, 28.4, "cabins", 0), (28.4, 31.6, "", 1)]
LAYOUT = []                                      # every module of homes: where, which way it looks, kind, windows, lit
VIEWS_OF = {"Room_Control": (-31, 31, -1), "Room_Missing": (25, 72, 1), "Room_Guest_Quarters": (-66, -22, 1), "Room_Meeting": (34, 56, -1)}
BROW = 7.05                                      # the promenade's glass runs from waist height up to here


def near_road(p, r):
    """True where a tube or its flare covers the hall's skin."""
    return abs(p.y) > 20 and min(math.hypot(p.x, p.z - z) for z in (TUBE_Z, -TUBE_Z)) < r


def home(kind, mid, per):
    """Window places along the wall: one family home with a big room and two bedrooms, or two cabins."""
    return [mid + o * per for o in {"family": (-2.9, -1.9, .9, 2.8), "pair": (-2.6, -1.6, 1.6, 2.6), "stores": ()}[kind]]


def heart():
    for z0, z1, what, tone in ROWS:
        ring = (rho(z0) + rho(z1)) / 2
        promenade = what == "promenade"
        n = 48 if promenade else max(8, 4 * round(ring * T / 4 / MODULE))
        for k in range(n):
            a0, a1 = -180 + 360 * k / n, -180 + 360 * (k + 1) / n
            lock = z0 < 9.3 < z1 and a0 < 135 <= a1                                # one wide plate carries the airlock's door
            if lock:
                a1 += 360 / n
            elif z0 < 9.3 < z1 and a0 - 360 / n < 135 <= a0:
                continue
            mid, zc = (a0 + a1) / 2, z0 + .3 + 1.5
            per = math.degrees(1 / rho(zc))
            holes, lit, kind = [], [True, True], "stores"
            if promenade:                        # two panes wide and four high, each small enough for two people to carry. Slim bars between them, and a strong rib behind every other joint
                wide = (a1 - a0) / per
                for o in (-.5, .5):
                    c, w = mid + o * (wide - .36) / 2 * per, ((wide - .36) / 4 - .05) * per
                    for j in range(4):
                        h = (BROW + .6) / 4
                        lo, hi = -.6 + h * j + .05, -.6 + h * (j + 1) - .05
                        if not any(near_road(on_hall(c + q * w, z), 6.1) for q in (-1, 1) for z in (lo, hi)):
                            holes.append((c - w, c + w, lo, hi, GLASSES(True)))
            elif what.startswith("Deck"):
                for room, (lo, hi, big) in VIEWS_OF.items():
                    if ROOMS[room]["deck"] == what and lo < mid < hi:
                        w, h = (.9, .95) if big < 0 else (.5, .6) if room == "Room_Guest_Quarters" else (.9, .85)
                        for o in ((-3.0, -1.0, 1.0, 3.0) if w > .6 else (-2.9, -1.7, 1.7, 2.9)):
                            a = mid + o * per
                            if not near_road(on_hall(a, zc), 7.4) and not in_sill(on_hall(a, zc), 2):
                                holes.append((a - w * per, a + w * per, zc - h, zc + h, GLASSES(True)))
                        kind = room
            elif what == "cabins" and not any(in_sill(on_hall(a, z), 1.0) or near_road(on_hall(a, z), 6) for a in (a0, mid, a1) for z in (z0, z1)):
                kind = ("family", "pair", "family", "stores")[(k + int(z0)) % 4]
                lit = [rnd.random() < .72 for _ in range(2)]
                if kind == "family":
                    lit[1] = lit[0]
                for a in home(kind, mid, per):
                    holes.append((a - .3 * per, a + .3 * per, zc - .5, zc + .5, GLASSES(lit[a > mid])))
                f, top, r = z0 + .3, z1, min(rho(z0), rho(z1)) - .45
                p = on_hall(mid if not holes else (holes[0][0] + holes[0][1]) / 2, zc)
                LAYOUT.append(dict(at=p, out=hall_out(p), kind=kind, n=len(holes), lit=lit, sec=homes(mid, (z0 + z1) / 2), f=f, top=top - .3, a=(a0, a1),
                                   place=lambda a, z, d, r=r: on_hall(a, 0, r - d) + Vector((0, 0, z))))
            if lock:
                holes = [(135 - .85 / rho(9.3) * 57.2958, 135 + .85 / rho(9.3) * 57.2958, 8.18, 10.53, "bare")]
            elif not promenade:
                holes = [h for h in holes if min(abs((h[0] + h[1]) / 2 - b) for b in BUTTRESS) > 3.2 + (h[1] - h[0]) / 2]
            mat = {0: PEARL if random.Random(f"h{z0}{k}").random() < .86 else PALE, 1: PALE, 2: BLUE}[tone]
            plate(homes(mid, (z0 + z1) / 2), on_hall, (a0, a1), (z0, z1), mat, (0, 0, HALL_Z), holes, trim=(SHADE, .045, .05) if promenade else (SHADE, .12, .1) if kind.startswith("Room") and "Guest" not in kind else None,
                  step=1.9, skip=lambda p: near_road(p, 3.7) or in_sill(p, -1.0), reveal=.13 if promenade else .34)
    for s in (1, -1):                            # the two ends
        z = ROWS[-1][1] if s > 0 else ROWS[0][0]
        sec = "Crown" if s > 0 else "Foot_Fore"
        r = rho(z)
        prof = [(r - .2, z - .3 * s), (r + .1, z), (r - .4, z + .45 * s), (r - 5, z + 1.3 * s), (r - 5.3, z + 1.3 * s), (r - 5.3, z + 3.4 * s), (r - 5.8, z + 3.9 * s), (r - 13, z + 4.6 * s), (r - 13.3, z + 4.6 * s), (r - 13.3, z + 6.3 * s), (r - 13.8, z + 6.8 * s), (0, z + 7.3 * s)]
        rev(sec, prof, Matrix(), [BRONZE, BRONZE, PEARL, SHADE, BLUE, PALE, PEARL, SHADE, BLUE, PALE, PEARL], 72)
    for k in range(24):                          # a rib on every other joint carries the decks above. The shutters run in its sides
        a = 15 * k + 7.5
        top = 7.3 if not near_road(on_hall(a, 7), 6) else 4.0
        pts = [on_hall(a, -1.8 + (top + 1.8) * i / 6) for i in range(7)]
        beam(CORE, pts, [hall_out(p) for p in pts], .42, .95, PALE, .1)
    for a in BUTTRESS:                           # six armored buttresses, kin of the petals on their ships: each stands over a bulkhead, clear of the shutters' way
        zs = [z for z in (-26.5, -24, -21, -18, -15, -12, -9, -6.5, -4.6, -3.6, 0, 3.5, 7.0, 8.2, 10, 13, 17, 21, 25, 28, 30) if not in_sill(on_hall(a, z), 1.2)]
        pts = [on_hall(a, z) + hall_out(on_hall(a, z)) * (1.2 if -5 < z < 8 else 0) for z in zs]
        for i, j in ((0, sum(z < CORE_LOW for z in zs)), (sum(z < CORE_LOW for z in zs) - 1, sum(z < CORE_HIGH for z in zs)), (sum(z < CORE_HIGH for z in zs) - 1, len(zs))):
            if j - i > 1:
                sec, q, o = homes(a, (zs[i] + zs[j - 1]) / 2), pts[i:j], [hall_out(on_hall(a, z)) for z in zs[i:j]]
                beam(sec, q, o, 2.7, 1.3, PALE, .22, .06)
                q = [p + n * 1.2 for p, n in zip(q, o)]
                q[0], q[-1] = q[0].lerp(q[1], .2), q[-1].lerp(q[-2], .2)
                beam(sec, q, o, 1.1, .2, BLUE, .05, .05)
    # the shutters' housing under the glass, and a slim brow over it
    rev(CORE, [(R - .1, -4.4), (R + 1.05, -4.3), (R + 1.15, -4.1), (R + 1.15, -2.2), (R + 1.05, -2.05), (R + .9, -2.05), (R + .9, -3.9), (R + .12, -3.9)], Matrix(), [SHADE, PALE, PALE, PALE, BRONZE, DARK, DARK], 144)
    for a0 in (12, 192):                         # the brow stops at the supply tubes
        rev(CORE, [(R - .1, 7.2), (R + .9, 7.3), (R + 1.0, 7.45), (R + .9, 7.6), (R - .1, 7.7)], Matrix(), BRONZE, 120, ((a0 - 90) / 360, (a0 + 156 - 90) / 360))
    for j in range(4):                           # four rings of armor slats, one inside the other. They rise and close the whole window wall
        N = f"Promenade_Shutter_{j + 1}"
        q, hi = R + .78 - .17 * j, -2.15
        rise = (4 - j) * 2.38 - .06
        for k in range(24):
            a = 15 * k
            if near_road(on_hall(a, hi - 1 + rise), 7.2) or near_road(on_hall(a + 6, hi - 1 + rise), 6.2) or near_road(on_hall(a - 6, hi - 1 + rise), 6.2):
                continue
            L = [[on_hall(a + 6.95 * (-1 + 2 * i / 6), 0, r) + Vector((0, 0, z)) for i in range(7)] + [on_hall(a + 6.95 * (1 - 2 * i / 6), 0, r - .11) + Vector((0, 0, z)) for i in range(7)] for z, r in ((hi - 2.45 - .04 * j, q), (hi - .04 * j, q))]
            solid((CORE, N), L, PALE if j % 2 else BLUE)
        NODES[N] = dict(sec=CORE, pivot=Vector((0, 0, hi)), moved=(Vector((0, 0, hi + rise)), None), rest=(Vector((0, 0, hi)), None), clip="Shutters_Close")
    for w in ("fore", "aft"):
        for z in (TUBE_Z, -TUBE_Z):
            flare(CORE if w == "fore" else "Berth_Aft", Road(WAYS[w], z))


def doors(name, M, w, h, clip, sec=CORE, thick=.16):
    """A pair of blast doors that slide apart, in the frame M: X across the way, Z up it is not: Y is up. w and h are the opening."""
    for s in (1, -1):
        N = f"{name}_{'L' if s > 0 else 'R'}"
        block((sec, N), M @ Matrix.Translation((s * w / 4, h / 2, -thick / 2)), w / 2 - .02, h, thick, SHADE, .03, .03)
        block((sec, N), M @ Matrix.Translation((s * w / 4, h * .5, thick / 2 - .02)), w / 2 - .35, .5, .04, WHITE_PAINT, .01, .05)
        side = (M.to_3x3() @ Vector((s, 0, 0))) * (w / 2)
        at = M @ Vector((s * w / 4, h / 2, 0))
        NODES[N] = dict(sec=sec, pivot=at, moved=(at, None), rest=(at + side, None), clip=clip)


def inner_core():
    """The rooms' walls and floors inside the hall, plain for now: what the windows show, and what a cut lays bare."""
    K = (CORE, "Inside")
    for d in (17.8, 8.2, -1.6, -10.6, 7.6, 12.6, 21.9, -5.0):
        r = min(rho(d), rho(d - .3)) - .45
        solid(K, [[Vector((r * sin(T * i / 72), -r * cos(T * i / 72), z)) for i in range(72)] for z in (d - .36, d - .06)], SHADE if d in (7.6, -1.6) else PALE)
    K = (CORE, "View_Promenade")                 # a game hides the node View_<Room> once it has loaded that room
    f, g, top = -1.6, 3.0, 7.3                   # the promenade's floor, its gallery's floor and its ceiling
    rev(K, [(GALLERY - .1, g - .5), (GALLERY + .04, g - .5), (GALLERY + .04, g - .24), (GALLERY - .1, g - .24), (GALLERY - .1, g - .5)], Matrix(), BRONZE, 96)
    for k in range(24):                          # the inner side. Before the lift it holds rooms below and offices above; behind it the muster court is open to the top
        a0, a1 = -180 + 15 * k, -165 + 15 * k
        front = -90 <= a0 < 90
        arc = lambda r0, r1, z0, z1, m, b0=a0, b1=a1: solid(K, [[on_hall(b0 + (b1 - b0) * i / 4, 0, r) + Vector((0, 0, z)) for i, r in [(i, r0) for i in range(5)] + [(4 - i, r1) for i in range(5)]] for z in (z0, z1)], m)   # noqa: E731
        if front:
            arc(21.62, 22.06, f - .02, f + .5, BLUE)
            arc(21.72, 22, f + .05, 2.0, PALE, a0 + .1, a0 + 2.6)
            arc(21.72, 22, f + .05, 2.0, PALE, a1 - 2.6, a1 - .1)
            arc(21.3, 21.4, f + .5, 2.0, GLOW if k % 3 else SHADE, a0 + 2.6, a1 - 2.6)
            arc(21.72, 22, 2.0, g + .9, SHADE)
            arc(21.72, 22, g + 2.9, top, SHADE)
            arc(21.3, 21.4, g + .9, g + 2.9, GLOW if k % 2 else DARK)
        arc(22, GALLERY, g - .28, g, SHADE)      # the gallery, all the way round
        for r in (GALLERY - .07, *(() if front or 120 < abs((a0 + a1) / 2) < 150 else (22.03,))):      # a rail on both sides where the court is open
            arc(r, r + .04, g + .12, g + .98, CLEAR)
            arc(r - .02, r + .07, g + 1.0, g + 1.07, BRONZE)
        a = (a0 + a1) / 2
        o = on_hall(a, 0, 1)
        block(K, frame(on_hall(a, 0, 29.6) + Vector((0, 0, top - .02)), (0, 0, -1), o), .5, 6.6, .14, WORK, .02, .1)      # light over the walk, over the gallery, and under it
        block(K, frame(on_hall(a, 0, 23.9) + Vector((0, 0, top - .02)), (0, 0, -1), o), .35, 4.6, .12, LAMP, .02, .1)
        block(K, frame(on_hall(a, 0, 23.8) + Vector((0, 0, g - .29)), (0, 0, -1), o), .3, 4.4, .08, WORK, .02, .08)
        for s in (-1, 1):                        # slim posts under the gallery's edge
            q = on_hall(a0 + 7.5 + s * 3.75, 0, GALLERY - .3)
            rod(K, q + Vector((0, 0, f)), q + Vector((0, 0, g - .28)), .11, BRONZE, 12)
        q = on_hall(a + 7.5, 0, 32.4) + Vector((0, 0, f))                          # low benches by the glass, clear of the view
        block(K, frame(q, (0, 0, 1), on_hall(a + 7.5, 0, 1)), .5, 2.4, .42, SHADE, .05, .1)
    solid(K, [[Vector(p) for p in ((-22, 1.75, z), (22, 1.75, z), (22, 1.55, z), (-22, 1.55, z))] for z in (f, top)], SHADE)
    for s in (-1, 1):                            # the muster court: two broad stairs up to the gallery, and lockers with a suit for everyone on the ring
        for i in range(23):
            z = f + .2 * (i + 1)
            block(K, frame((s * (5.2 + i * .34), 16.5, z - .2), (0, 0, 1), (1, 0, 0)), .36, 3.4, .2, SHADE, .02, .03)
        solid(K, [[Vector((s * x, y, z)) for x, z in ((5.0, f), (5.5, f), (13.0, g - .3), (13.0, g - .02), (12.6, g - .02), (5.0, f + .25))] for y in (14.6, 14.77)], PALE)
        block(K, frame((s * 15.1, 16.9, g - .29), (0, 0, 1), (1, 0, 0)), 4.2, 4.2, .28, SHADE, .02, .05)
        for i in range(7):
            block(K, frame((s * (5.0 + i * 2.3), 2.3, f), (0, 0, 1), (1, 0, 0)), 2.0, .7, 2.5, BLUE if i % 3 == 0 else PALE, .04, .06)
    rev(K, [(0, 0), (3.4, 0), (3.4, .35), (3.1, .45), (0, .45)], frame((0, 11.0, f), (0, 0, 1)), SHADE, 48)
    block(K, frame((0, 11.0, f + .45), (0, 0, 1), (1, 0, 0)), .5, 4.2, 6.2, DARK, .05, .1)          # the board of arrivals, two decks high
    for s in (-1, 1):
        block(K, frame((s * .27, 11.0, f + 3.9), (s, 0, 0), (0, 0, 1)), 4.4, 3.6, .05, FIELD, .01, .05)
    bulkheads(K, f, g, top)
    arrivals((CORE, "View_Arrivals"))
    for r in ("Room_Arrivals", "Room_Missing", "Room_Meeting", "Room_Guest_Quarters", "Room_Control", "Room_Medical", "Room_Transporter", "Room_Security"):
        q, K = ROOMS[r], (CORE, "View_" + r[5:])
        o, f0 = [Vector(p) for p in q["outline"]], FLOOR[q["deck"]]
        mid = sum(o, Vector((0, 0))) / len(o)
        area = sum(a.x * b.y - b.x * a.y for a, b in zip(o, o[1:] + o[:1]))
        for a, b in zip(o, o[1:] + o[:1]):
            m = (a + b) / 2
            if m.length > 29.5 or r == "Room_Control" and m.length > 20 or r == "Room_Meeting" and (m - mid).dot(m) > 60:
                continue                         # the windows' side stays open
            n = (b - a).normalized()
            n = Vector((n.y, -n.x)) * (.12 if area > 0 else -.12)
            solid(K, [[Vector((*p, z)) for p in (a, b, b + n, a + n)] for z in (f0, f0 + q["height"] - .12)], PALE if r in ("Room_Meeting", "Room_Guest_Quarters") else SHADE)
        block(K, frame((*mid, f0 + q["height"] - .22), (0, 0, 1), (1, 0, 0)), 4, 4, .1, LIT, .02, .4)
    for z, y0, y1, x in ((17.8, -22.6, -15.5, 5), (17.8, -18.5, -15.5, 2), (-10.6, -23.5, -19, 19)):       # consoles of the control room and the register
        K = (CORE, "View_Control" if z > 0 else "View_Missing")
        for s in ((-1, 1) if x < 9 else (1,)):
            block(K, frame((s * x, y0, z), (0, 0, 1), (1, 0, 0)), 3.0, 1.1, 1.0, DARK, .05, .1)
            block(K, frame((s * x, y0, z + 1.0), (0, .5, 1), (1, 0, 0)), 2.7, .8, .05, FIELD, .01, .05)
    for a in range(26, 72, 6):                   # the register itself: a wall of open cases opposite the window
        p, q = on_hall(a, 0, 1), on_hall(a, 0, 20.5)
        if q.y < -10 and q.x > 13:
            block(K, frame(q + Vector((0, 0, -8.6)), p, (0, 0, 1)), 2.6, 1.9, .08, DARK, .02, .05)
            for i in range(9):
                block(K, frame(q + p * .08 + Vector((0, 0, -9.7 + i * .27)), p, (0, 0, 1)), .05, 1.5 - .1 * (i * 7 % 4), .02, LAMP if (i + a) % 5 else LIT, .004, .01)
    K = (CORE, "View_Meeting")
    M = Vector((15.56, -15.56, 8.2))
    rev(K, [(0, .7), (2.6, .7), (2.7, .74), (2.6, .78), (0, .78)], frame(M, (0, 0, 1)), SHADE, 40)
    for k in range(12):
        a = T * k / 12
        block(K, frame(M + Vector((3.5 * cos(a), 3.5 * sin(a), 0)), (0, 0, 1), (cos(a), sin(a), 0)), .6, .6, .48, BLUE, .05, .15)
    for m in LAYOUT:                             # homes behind every other window
        if m["n"]:
            cell((m["sec"], "Inside"), m["place"], m["a"], m["f"], m["top"], m["lit"], m["kind"])


BUTTRESS = (37.5, 97.5, 157.5, -157.5, -97.5, -37.5)
GALLERY = 26.2                                   # the gallery's edge


def bulkheads(K, f, g, top):
    """Six frames cut the promenade into parts that hold air on their own. A curtain of four slats closes the walk, and two pairs of hinged doors close the gallery and the way under it."""
    for k, a in enumerate(BUTTRESS):
        n, o = on_hall(a + 90, 0, 1), on_hall(a, 0, 1)
        n.z = o.z = 0
        at = lambda r, z: on_hall(a, 0, r) + Vector((0, 0, z))                     # noqa: E731,B023
        for r, w in ((22.25, .5), (GALLERY + .25, .5), (32.95, .6)):
            block(K, frame(at(r, f), (0, 0, 1), o), w, 1.2, top - f - .02, SHADE, .05, .08)
        block(K, frame(at(29.6, 5.3), (0, 0, 1), o), 6.2, 1.2, top - 5.34, SHADE, .05, .05)
        block(K, frame(at(24.3, 5.4), (0, 0, 1), o), 3.6, 1.2, top - 5.44, SHADE, .05, .05)
        for s in (-1, 1):
            block(K, frame(at(29.6, 5.9) + n * s * .6, n * s, o), 5.4, .5, .03, WHITE_PAINT, .005, .05)
            block(K, frame(at(29.6, 5.42) + n * s * .6, n * s, o), 5.4, .1, .05, LAMP, .01, .03)
        for j in range(4):
            N = f"Bulkhead_{k + 1:02d}_Slat_{j + 1}"
            p = at(29.6, 5.34) + n * (-.33 + .22 * j)
            block((CORE, N), frame(p, (0, 0, 1), o), 6.15, .16, 1.74, BLUE if j % 2 else PALE, .03, .03)
            NODES[N] = dict(sec=CORE, pivot=p, moved=(p - Vector((0, 0, 1.735 * (4 - j))), None), rest=(p, None), clip="Bulkheads_Close")
        for low, h, tag in ((f + .01, 4.25, "Lower"), (g + .01, 2.35, "Upper")):
            for s, r in ((1, 22.52), (-1, GALLERY - .02)):
                N = f"Bulkhead_{k + 1:02d}_{tag}_{'In' if s > 0 else 'Out'}"
                p = at(r, low)
                block((CORE, N), frame(p + o * s * .90, (0, 0, 1), o), 1.74, .12, h, PALE, .03, .03)
                block((CORE, N), frame(p + o * s * .90 + Vector((0, 0, h * .5)) + n * .06, n, o), 1.2, .3, .02, WHITE_PAINT, .004, .03)
                NODES[N] = dict(sec=CORE, pivot=p, moved=(p, None), rest=(p, Quaternion((0, 0, 1), rad(90 * s))), clip="Bulkheads_Close")


def arrivals(K):
    """Everyone who docks walks through a scanner here. Blast doors close both ends of the berths' ways in."""
    f, y = -10.6, -18.6
    for i, x in enumerate((-4.2, 0, 4.2)):                                         # three gates across the hall: two for people and a wide one for stretchers and crates
        w = 1.5 if i != 1 else 2.2
        for s in (-1, 1):
            block(K, frame((x + s * (w / 2 + .22), y, f), (0, 0, 1), (1, 0, 0)), .44, 1.5, 2.75, PALE, .06, .12)
            block(K, frame((x + s * (w / 2 + .0), y, f + 1.35), (-s, 0, 0), (0, 0, 1)), 2.3, .16, .03, FIELD, .005, .05)
        block(K, frame((x, y, f + 2.75), (0, 0, 1), (1, 0, 0)), w + .88, 1.5, .4, SHADE, .06, .12)
        block(K, frame((x, y + .76, f + 2.95), (0, 1, 0), (1, 0, 0)), .9, .22, .04, GO if i else OFF, .01, .06)
        N = f"Scanner_{i + 1:02d}"
        p = Vector((x, y - .5, f + 1.3))
        block((CORE, N), frame(p, (0, 1, 0), (1, 0, 0)), w - .06, 2.5, .04, FORCE, .01, .05)        # the sheet of light that passes over each visitor
        NODES[N] = dict(sec=CORE, pivot=p, moved=(p + Vector((0, 1.0, 0)), None), rest=(p, None), clip="Scan")
    for s in (-1, 1):                                                              # walls that leave no other way, the counter where weapons are handed in, and two guards' posts
        for x0, x1 in ((6.1, 11.8), (1.55, 2.75)):
            block(K, frame((s * (x0 + x1) / 2, y, f), (0, 0, 1), (1, 0, 0)), x1 - x0, .25, 2.75, SHADE, .04, .05)
        block(K, frame((s * 9.2, y + 2.6, f), (0, 0, 1), (1, 0, 0)), 4.2, 1.1, 1.1, BLUE, .05, .12)
        block(K, frame((s * 9.2, y + 2.55, f + 1.1), (0, -.35, 1), (1, 0, 0)), 3.4, .7, .05, FIELD, .01, .05)
        for i in range(4):
            block(K, frame((s * 11.6, y - 4.6 + i * 1.1, f), (0, 0, 1), (1, 0, 0)), .6, 1.0, 2.1, DARK if i % 2 else PALE, .03, .05)
        block(K, frame((s * 6.5, -14.8, f + 5.24), (0, 0, -1), (1, 0, 0)), 9, .4, .12, WORK, .02, .1)
        block(K, frame((s * 6.5, -21.4, f + 5.24), (0, 0, -1), (1, 0, 0)), 9, .3, .12, LAMP, .02, .1)
    for i, (yy, d) in enumerate(((-24.05, -1), (-43.0, -1), (4.75, 1), (43.0, 1))):
        doors(f"BlastDoor_{i + 1:02d}", frame((0, yy, f), (0, d, 0), (1, 0, 0)) @ (Matrix() if d < 0 else Matrix.Rotation(T / 2, 4, "Z")), 2.5, 2.6, "BlastDoors_Close", CORE if i != 3 else "Berth_Aft")


def cell_uv(k, x, y, w, h):
    """A rectangle of cell k in cabins.jpg, in pixels from its upper left: the picture places of its corners, lower left first, against the clock. window_views.py takes
    these views from finished rooms."""
    x, y = k % 4 * 1024 + x + 1.5, k // 4 * 1024 + y + 1.5
    a, b, c, d = x / 4096, (x + w - 3) / 4096, 1 - (y + h - 3) / 4096, 1 - y / 4096
    return (a, c), (b, c), (b, d), (a, d)


def tone_uv(k, lo=.08, hi=.92):
    """One of the plain tones, darker below than above."""
    return cell_uv(15, k % 8 * 128 + 40, 400 + k // 8 * 192 + 192 * (1 - hi), 48, 192 * (hi - lo))


FACES = {"back": (0, 0, 1, 352), "floor": (0, 352, 1, 224), "ceiling": (0, 576, 1, 160), "left": (0, 736, .5, 288), "right": (.5, 736, .5, 288)}      # where each side of a room lies in its cell


def cell(K, place, a, f, top, lit, kind):
    """The rooms behind one set of windows: a real room, seen from its window and cast onto the five sides of a box. place(along, height, depth)."""
    mid = (a[0] + a[1]) / 2
    up = Vector((0, 0, 1))
    for i, (p, q) in enumerate(((a[0], mid), (mid, a[1]))):
        mat = CABIN if lit[i] else UNLIT
        r = random.Random(f"{f:.1f} {p:.4f} {i}")
        w = (place(q, f, 4) - place(p, f, 4)).length
        if (place(q, f, 2) - place(p, f, 2)).cross(up).dot(place(p, f, 4) - place(p, f, 0)) < 0:
            p, q = q, p                                                            # from left to right, as somebody sees it who looks in
        if w < 4.3:
            n = r.randrange(10)
            k, x0, wide = 9 + n // 2, 512 * (n % 2), 512
        else:
            k, x0, wide = 2 + r.randrange(7), 0, 1024

        def side(name, v0=0.0, v1=1.0):
            x, y, w_, h_ = FACES[name]
            c = cell_uv(k, x0 + wide * x, y + h_ * v0, wide * w_, h_ * (v1 - v0))  # noqa: B023
            return list(c)
        centre = (place(p, f, 2) + place(q, top, 2)) / 2

        def lay(pts, uv):
            V = [place(*c) for c in pts]
            flip = (V[1] - V[0]).cross(V[2] - V[1]).dot(centre - V[0]) < 0         # noqa: B023
            add(K, V, [[3, 2, 1, 0] if flip else [0, 1, 2, 3]], mat, [uv[::-1] if flip else uv])                   # noqa: B023
        lay([(p, f, 4), (q, f, 4), (q, top, 4), (p, top, 4)], side("back"))
        lay([(p, f, 0), (q, f, 0), (q, f, 4), (p, f, 4)], side("floor"))
        lay([(p, top, 0), (q, top, 0), (q, top, 4), (p, top, 4)], side("ceiling"))
        for e, name in ((p, "left"), (q, "right")):
            c = side(name)
            if name == "right":                                                    # this one runs from the back wall to the window
                c = [c[1], c[0], c[3], c[2]]
            lay([(e, f, 0), (e, f, 4), (e, top, 4), (e, top, 0)], c)
        if r.random() < (.30 if lit[i] else .6):                                   # a curtain, drawn as people like it
            part, e = r.choice((.18, .30, .48)), r.random() < .5
            c0, c1 = (p, p + (q - p) * part) if e else (q - (q - p) * part, q)
            V = [place(c0, f + .02, .16), place(c1, f + .02, .16), place(c1, top - .02, .16), place(c0, top - .02, .16)]
            uv = list(cell_uv(15, 256 * r.choice((0, 1, 2, 2, 3)), 784, 256, 240))
            flip = (V[1] - V[0]).cross(V[2] - V[1]).dot(centre - V[0]) > 0         # its outer side is the one that shows
            add(K, V, [[3, 2, 1, 0] if flip else [0, 1, 2, 3]], mat, [uv[::-1] if flip else uv])


# ---------------------------------------------------------------- berths
def berth(n, way):
    """Two gangways, one above the other: families and guests below, supplies above. The ship's bow comes in between, in front of the promenade."""
    w = WAYS[way]
    sec = CORE if n == 1 else "Berth_Aft"
    for z, who in ((-TUBE_Z, "P"), (TUBE_Z, "S")):
        road = Road(w, z)
        s = -1 if z < 0 else 1
        tube(sec, road, 36.3, TRUNK - 2.6, who == "P", step=3.6)
        # the end of the fixed tube: a collar block that carries the clamps, the service arm and the lamps
        M = frame(road.at(TRUNK - 2.6, 0, 0), w, (0, 0, 1))
        rev(sec, [(4.2, 0), (5.0, .35), (5.25, .9), (5.25, 2.1), (5.0, 2.5), (3.55, 2.6), (3.45, 2.4), (3.45, 0)], M, [SHADE, BRONZE, PEARL, BRONZE, SHADE, DARK, DARK], 64)
        k = 2 * n - 1 + (s > 0)
        K = (sec, f"Berth_{n:02d}_Gangway_{who}")                                  # P for people, S for supplies
        rev(K, [(2.62, -12.2), (3.2, -12.2), (3.2, -.55), (2.62, -.5)], frame(road.at(TIP - .95, 0, 0), w, (0, 0, 1)), [DARK, PALE, SHADE], 48)
        g = frame(road.at(TIP - .95, 0, 0), w, (0, 0, 1))                           # the floor inside, level with the station's, and light along it
        block(K, g @ Matrix.Translation((-1.2, 0, -12.2)) @ Matrix.Rotation(T / 4, 4, "Y") @ Matrix.Translation((-5.85, 0, -.1)), 11.7, 2.4, .1, SHADE, .01, .02)
        for i in (1, 2, 3):
            LAMPS.append((f"Lamp_Gangway_{k:02d}_{i:02d}", g @ Vector((1.9, 0, -3.0 * i)), sec, 9, .1, 3.0, K[1]))
        for y in (-1.05, 1.05):
            block(K, g @ Matrix.Translation((-1.2, y, -12.2)) @ Matrix.Rotation(T / 4, 4, "Y") @ Matrix.Translation((-5.85, 0, -.01)), 11.5, .05, .03, LIT, .005, .01)
        for x in (-9, -6, -3):
            rev(K, [(3.2, x - .12), (3.3, x - .08), (3.3, x + .08), (3.2, x + .12)], frame(road.at(TIP - .95, 0, 0), w, (0, 0, 1)), BRONZE, 48)
        port(K, k, road.at(TIP - .95, 0, 0), w)
        NODES[K[1]] = dict(sec=sec, pivot=road.at(TIP, 0, 0), moved=(road.at(TIP + REACH, 0, 0), None), clip=f"Berth_{n:02d}_Gangway_Extend")
        for i, x in enumerate((1, -1)):                                            # clamps: folded out to the sides, they swing in to hold a bow by its ring
            j = (1 if s < 0 else 3) + i
            clamp(sec, n, j, road, x)
        for a in (45, 135, 225, 315):                                              # four guide bars frame each gangway
            rev((sec, f"Berth_{n:02d}_GuideLights"), [(4.28, 0), (4.3, .06), (4.52, .06), (4.54, 0)], frame(road.at(TRUNK - .03, 0, 0), w, (0, 0, 1)), LAMP, 8, ((a - 14) / 360, (a + 14) / 360))
        for a in (0, 180):
            q = road.at(TRUNK - 5.6, a, TUBE_R + .05)
            o = (q - road.at(TRUNK - 5.6, 0, 0)).normalized()
            text(sec, frame(q, o, Vector((0, 0, 1)).cross(o)), f"{n}{who}", 2.1, WHITE_PAINT)
        a = 90 * s                                                                 # a service arm for power, air and water, folded along the tube
        p = road.at(TRUNK - 1.4, a, 5.2)
        N = f"Berth_{n:02d}_ServiceArm_{who}"
        up = Vector((0, 0, s))
        rev(sec, [(1.1, -.2), (1.1, .3), (.9, .45), (0, .45)], frame(p, up), SHADE, 24)
        K = (sec, N)
        q = p + up * 1.0
        rod(K, p + up * .4, p + up * 1.6, .55, BRONZE, 20)
        e = q - w * 8.0
        rod(K, q, e, .42, PALE, 16, .32)
        rod(K, e + Vector((0, 0, s * .1)), q - w * 1.2 + up * .85, .24, DARK, 12)
        rod(K, e, e + up * .9, .4, BRONZE, 16)
        rev(K, [(.3, 0), (.62, .15), (.62, .6), (.5, .7), (0, .7)], frame(q - w * 1.2 + up * .85, w), SHADE, 20)
        NODES[N] = dict(sec=sec, pivot=q, moved=(q, Quaternion(w.cross(up), rad(100))), clip=f"Berth_{n:02d}_Service_Extend")
        for i, x in enumerate((1, -1)):                                            # may come, must wait
            q = road.at(TRUNK - 1.3, 90 * s - x * 32 * s, 5.2)
            o = (q - road.at(TRUNK - 1.3, 0, 0)).normalized()
            M = frame(q, o, w)
            block(sec, M, 1.1, .8, .5, SHADE, .06, .12)
            rev((sec, f"Berth_{n:02d}_Light_{'Go' if x > 0 else 'Wait'}_{who}"), [(.28, 0), (.28, .12), (.16, .2), (0, .22)], frame(q + o * .25 + w * .55, w), GO if x > 0 else OFF, 16)
    for name, d in (("Rest", 0), ("Approach", 190), ("Hold", 420)):
        mark(f"Dock_{n:02d}_{name}", w * (TIP + REACH + SHIP_PORT[0] + d), -w, sec)


SHIP_PORT = (113.2, 9.4)                         # how far from its middle the home ship's collars lie, and how far from its axis


def clamp(sec, n, j, road, x):
    w = road.way
    p = road.at(TRUNK - 1.3, 0 if x > 0 else 180, 5.9)
    o = road.across * x
    block(sec, frame(p - o * .95, o, w), 1.9, 1.7, .6, SHADE, .1, .2)
    name = f"Berth_{n:02d}_Clamp_{j}"
    K = (sec, name)
    rod(K, p + Vector((0, 0, -.9)), p + Vector((0, 0, .9)), .62, BRONZE, 32)
    # drawn closed: from the pivot forward and out to the ship's ring, then folded out to the side
    goal = w * (TIP + REACH + 2.75) + road.across * x * 11.0 + Vector((0, 0, road.z))
    d = (goal - p).normalized()
    elbow = p.lerp(goal, .55) + o * 1.3
    for z in (-.42, .42):
        rod(K, p + Vector((0, 0, z)), elbow + Vector((0, 0, z)), .3, PEARL, 24, .26)
    rod(K, elbow + Vector((0, 0, -.7)), elbow + Vector((0, 0, .7)), .42, BRONZE, 24)
    rod(K, elbow, goal - d * 1.0, .34, PEARL, 24, .28)
    block(K, frame(goal - d * 1.1, d, (0, 0, 1)), 1.7, .8, .5, BRONZE_W, .08, .15)
    for z in (-.58, .58):
        block(K, frame(goal - d * .75 + Vector((0, 0, z)), d, (0, 0, 1)), .36, .7, .7, DARK, .05, .1)
        for y in (-.20, .20):                                                      # the jaws' pads are bolted on, for they wear out
            bolt(small(K), frame(goal - d * .05 + Vector((0, 0, z)), d, (0, 0, 1)) @ Matrix.Translation((.10 * (1 if z > 0 else -1), y, 0)), .026)
    e_ = d.cross(Vector((0, 0, 1))).normalized()
    for t in (-1, 1):
        F = frame(goal - d * .85 + e_ * t * .40, e_ * t, Vector((0, 0, 1)).cross(e_ * t))
        sign(small(K), F, f"CLAMP {j}|KEEP|CLEAR", .050)
        for x in (-.62, .62):
            for y in (-.17, .17):
                bolt(small(K), F @ Matrix.Translation((y, x, 0)), .022)
    fold = Quaternion((0, 0, 1), rad(150) * (1 if w.cross(o).z > 0 else -1))                # out and back, to lie along the tube
    NODES[name] = dict(sec=sec, pivot=p, moved=(p, None), rest=(p, fold), clip=f"Berth_{n:02d}_Clamps_Close")


def bay(out, up):
    """The cargo bay, in the foot of the post: two lanes straight in from open space."""
    sec, K = CORE, (CORE, "Bay_Inside")
    q = ROOMS["Room_Cargo"]
    f, h, x0, x1, y0 = -10.6, 1.4, 66.5, 94.2, 15.5
    w, top = 14.0, -1.0                                                            # the mouth: 28 m wide, 9.6 m high
    pts = lambda g, r: [(cy + r * cos(T / 4 * (t + i / 5)), cz + r * sin(T / 4 * (t + i / 5))) for cy, cz, t in ((w + g - r, top + g - r, 0), (-w - g + r, top + g - r, 1), (-w - g + r, f - g + r, 2), (w + g - r, f - g + r, 3)) for i in range(6)]   # noqa: E731
    lv = [(.03, .09, x1 - .6, SHADE), (.03, .09, HUB1 + .25, BRONZE), (.18, .35, HUB1 + .42, BRONZE), (.72, .6, HUB1 + .42, BRONZE), (.9, .7, HUB1 + .2, SHADE), (.9, .7, HUB1 - .5, SHADE)]
    V = [Vector((x, y, z)) for g, r, x, _ in lv for y, z in pts(g, r)]
    F = [[k * 24 + i, k * 24 + (i + 1) % 24, (k + 1) * 24 + (i + 1) % 24, (k + 1) * 24 + i] for k in range(5) for i in range(24)]
    add(sec, V, [a[::-1] for a in F], [m for *_, m in lv[1:] for _ in range(24)])
    add((sec, "BayField_01"), [Vector((94.9, y, z)) for y, z in pts(.03, .09)], [list(range(24))], FORCE)
    lo, hi = (-10.6 - .9) * 1, -.1                                                 # the plates between the mouth's frame and the plates round it
    for a, b, c, d in ((-14.9, 14.9, top + .9, hi),):
        if d - c > .2:
            panel(sec, out, [(a, c * up), (b, c * up), (b, d * up), (a, d * up)], SHADE)
    del lo

    def wall(a, b, z0, z1, m):
        q = [Vector((*a, z0)), Vector((*b, z0)), Vector((*b, z1)), Vector((*a, z1))]
        n = (q[1] - q[0]).cross(q[3] - q[0]).normalized()
        n = n if n.dot(q[0] - Vector((80, 0, 0))) > 0 else -n
        add(K, q + [p + n * .12 for p in q], [[0, 1, 2, 3], [7, 6, 5, 4]], [m, DARK])
    xs, ys, e = (x0, 85.0 - PAD_M / 2, 85.0 + PAD_M / 2, x1), (-y0, -7.0 - PAD_M / 2, -7.0 + PAD_M / 2, 7.0 - PAD_M / 2, 7.0 + PAD_M / 2, y0), 4 * CELL_M
    for i, (a, b) in enumerate(zip(xs, xs[1:])):                                   # the pads are scraped by landing gear and darkened by hot drives
        for j, (c, d) in enumerate(zip(ys, ys[1:])):
            tile, pad_ = [(a, c), (b, c), (b, d), (a, d)], i == 1 and j in (1, 3)
            add(K, [Vector((*p, f)) for p in tile], [[0, 1, 2, 3]], PAD if pad_ else SHADE, [[(0, 0), (1, 0), (1, 1), (0, 1)] if pad_ else [(x / e, y / e) for x, y in tile]])
    add(K, [Vector((x, y, h)) for x, y in ((x0, -y0), (x1, -y0), (x1, y0), (x0, y0))], [[3, 2, 1, 0]], PALE)
    for s in (1, -1):
        wall((x0, s * y0), (x1, s * y0), f, h, PALE)
        wall((x1, s * y0), (x1, s * w), f, h, SHADE)
        wall((x0, s * 1.25), (x0, s * y0), f, f + 1.1, BLUE)
        wall((x0, s * 1.25), (x0, s * y0), f + 1.1, h, PALE)
        for i in range(4):                                                         # ribs, standing in the hub's frame lines
            x = 73.2 + i * 6.4
            block(K, frame((x, s * (y0 - .01), f), (0, 0, 1), (1, 0, 0)), .5, .5, h - f, SHADE, .05, .05)
        for i in range(3):
            block(K, frame((76.4 + i * 6.4, s * (y0 - .02), -3.2), (0, -s, 0), (1, 0, 0)), 3.4, .5, .12, LIT, .02, .1)
    wall((x0, -1.25), (x0, 1.25), f + 2.7, h, PALE)
    wall((x1, -w), (x1, w), top, h, SHADE)
    for x in (71.5, 78.5, 85.5, 91.5):
        for y in (-7, 7):
            LAMPS.append((f"Lamp_Bay_{len([l for l in LAMPS if 'Bay' in l[0]]) + 1:02d}", Vector((x + BAY_X, y, h - .25)), sec, 75, .8, 11, None))
        block(K, frame((x, 0, h - .12), (0, 0, 1), (1, 0, 0)), .8, 25, .1, LIT, .02, .1)
    block(K, frame((x0 - .02, 0, f), (1, 0, 0), (0, 0, 1)) @ Matrix.Translation((1.3, 0, 0)), 2.6, 2.4, .1, SHADE, .02, .05)     # the door to the arm
    for s in (1, -1):
        block(K, frame((x0 - .02, s * 1.45, f), (1, 0, 0), (0, 0, 1)) @ Matrix.Translation((1.4, 0, 0)), 3.0, .4, .3, BRONZE, .05, .05)
    block(K, frame((x0 - .06, 0, f + 2.95), (1, 0, 0), (0, 1, 0)), 3.3, .45, .36, BRONZE, .05, .05)
    block(K, frame((x0 - .06, 0, -3.9), (1, 0, 0), (0, 1, 0)), 11.0, 3.4, 1.16, SHADE, .08, .3)     # the control room looks over both lanes
    for y in (-4.1, -2.05, 0, 2.05, 4.1):
        block(K, frame((x0 + 1.1, y, -3.9), (1, 0, 0), (0, 1, 0)), 1.85, 2.1, .06, GLASS, .02, .08)
        block(K, frame((x0 + 1.17, y, -4.6), (1, 0, 0), (0, 1, 0)), 1.5, .08, .03, LAMP, .01, .03)
    for n, y in ((1, -7.0), (2, 7.0)):                                             # the pads: a ring, and a line to fly along
        M = frame((85.0, y, f), (0, 0, 1), (1, 0, 0))
        rev(K, [(5.2, 0), (5.2, .022), (4.9, .022), (4.9, 0)], M, BRONZE if n == 1 else WHITE_PAINT, 64)
        text(K, M @ Matrix.Translation((0, 0, .01)) @ Matrix.Rotation(T / 4, 4, 'Z'), str(n), 4.0, WHITE_PAINT)
        for o in (-6.3, 6.3):
            block(K, M @ Matrix.Translation((0, o, 0)), 17.6, .22, .020, WHITE_PAINT, .003, .05)
        for i in range(6):
            block(K, M @ Matrix.Translation((8.2, -5 + 2 * i, 0)), .9, .5, .026, LAMP, .003, .05)
        mark(f"Pad_{n:02d}", (85.0, y, f), (-1, 0, 0), sec)
        mark(f"BayApproach_{n:02d}", (160.0, y, f + 4.6), (-1, 0, 0), sec)
    for x, y, z, w_, d, m in ((68.6, 12.8, 0, 3, 2.4, BLUE), (68.6, 10.1, 0, 3, 2.4, PALE), (68.6, 12.8, 2.45, 3, 2.4, PALE), (68.6, 7.0, 0, 2.2, 2.2, WARM), (71.9, 13.4, 0, 2, 2, WARM), (68.6, -12.8, 0, 3, 2.4, PALE),
                              (68.6, -12.8, 2.45, 3, 2.4, BLUE), (68.6, -9.9, 0, 2.2, 2.2, BLUE), (71.8, -13.3, 0, 2, 2.4, PALE), (68.4, -7.2, 0, 1.4, 1.4, WARM)):
        block(K, frame((x, y, f + z), (0, 0, 1), (1, 0, 0)), w_, d, min(w_, d), m, .07, .1)
        CRATES.append((Vector((x + BAY_X, y, f + z + min(w_, d) / 2)), Vector((w_, d, min(w_, d))) / 2))
        block(K, frame((x, y, f + z + min(w_, d) * .48), (0, 0, 1), (1, 0, 0)), w_ + .04, d + .04, .12, BRONZE, .02, .1)
    for y in (-14.6, 14.6):                                                        # the crane over the cargo
        block(K, frame((70.6, y, h - .7), (0, 0, 1), (1, 0, 0)), 7.6, .4, .5, BRONZE, .04, .05)
    block(K, frame((70.0, 0, h - 1.2), (0, 0, 1), (1, 0, 0)), .7, 28.8, .55, BLUE, .05, .05)
    block(K, frame((70.0, 8.6, h - 1.9), (0, 0, 1), (1, 0, 0)), 1.2, 1.4, .7, SHADE, .06, .1)
    rod(K, (70, 8.6, h - 1.9), (70, 8.6, -3.6), .05, DARK, 8)
    block(K, frame((70, 8.6, -4.0), (0, 0, 1), (1, 0, 0)), .5, 1.6, .4, BRONZE, .05, .1)
    for i in range(4):                                                             # the door: four slats stacked over the mouth, which run down one behind the other
        N = f"BayDoor_01_Slat_{i + 1}"
        x = 94.05 - .34 * i - .62
        block((sec, N), frame((x, 0, top + .02), (0, 0, 1), (1, 0, 0)), .24, 2 * w + .5, 2.36, BLUE if i % 2 else PALE, .05, .05)
        NODES[N] = dict(sec=sec, pivot=Vector((x, 0, top)), moved=(Vector((x, 0, top - 2.4 * (i + 1))), None), clip="BayDoor_01_Open", backward=True)
    M = frame((HUB1, 0, 13.2), (1, 0, 0), (0, 1, 0))                               # the tractor beam looks out over the mouth
    rev(sec, [(2.5, -.3), (2.5, .3), (2.2, .55), (1.8, .55), (1.1, .2), (.4, .08), (0, .08)], M, [SHADE, SHADE, BRONZE, SHADE, SHADE, FIELD], 48)
    for j in range(4):
        t = T / 4 * j + T / 8
        rod(sec, M @ Vector((1.9 * cos(t), 1.9 * sin(t), .45)), M @ Vector((.7 * cos(t), .7 * sin(t), 1.3)), .12, BRONZE, 10)
    mark("Tractor_01", M @ Vector((0, 0, 1.4)), (1, -.0, -.25), sec)
    for i, y in enumerate((-16.4, 16.4)):                                          # may come, must wait
        rev((sec, f"Bay_01_Light_{'Go' if i else 'Wait'}"), [(.42, 0), (.42, .16), (.25, .28), (0, .32)], frame((HUB1 + .02, y, -4.2), (1, 0, 0)), GO if i else OFF, 20)
        rev(sec, [(.42, -.1), (.66, -.1), (.66, .12), (.5, .2), (.42, .2)], frame((HUB1 + .02, y, -4.2), (1, 0, 0)), SHADE, 20)
    for y in range(-12, 13, 4):
        block((sec, "Bay_01_GuideLights"), frame((HUB1 + .4, y, f - .45), (1, 0, 0), (0, 1, 0)), 2.2, .18, .06, LAMP, .02, .05)
    for (a, b), (c, d) in zip(pts(.03, .06), pts(.03, .06)[1:] + pts(.03, .06)[:1]):   # the emitter that holds the force field
        rod((sec, "BayEmitter_01"), (94.9, a, b), (94.9, c, d), .05, FIELD, 6)
    text(sec, frame((HUB1 - .01, 0, 4.3), (1, 0, 0), (0, 1, 0)), "CARGO", 3.4, BLUE)
    assert q["height"] == h - f


LAMPS = []                                       # name, place, section, watts, width, length, and what carries it: real lamps, straight down
LOCKS = []                                       # the way through each airlock: its axes, and its box along them
BODIES = []                                      # other shapes for the physics: name, section, the node it rides on, corners


def airlock(sec, n, hull, room, out, L, W, inner):
    """An airlock that two suited people use together, like those of their ships. hull(side, up): the station's skin, from the middle of the floor. room: the outer end
    of the chamber, in the middle of its floor. out: the way out. L, W: its length and half its width. inner: (how far in, which side) is the door to the station; side 0: the far end."""
    O, d, up = Vector(room), Vector(out).normalized(), Vector((0, 0, 1))
    w = up.cross(d)
    at = lambda o, s, z: O + d * o + w * s + up * z                                # noqa: E731
    H, D, h0, h1 = 2.5, .8, .03, 2.28
    mid, c = at(-L / 2, 0, 1.2), small(sec)
    R_ = Matrix((d, w, up))
    LOCKS.append((R_, np.array([[(R_ @ O).x - L + .05, (R_ @ hull(0, 1)).x + 2.5], [(R_ @ O).y - .85, (R_ @ O).y + .85], [(R_ @ O).z, (R_ @ O).z + 2.3]])))

    def face_(pts, m, to=mid):
        n_ = (pts[1] - pts[0]).cross(pts[2] - pts[1])
        add(sec, pts, [[0, 1, 2, 3] if n_.dot(to - pts[0]) > 0 else [3, 2, 1, 0]], m)

    def wall(a, b, door=None, half=.6):
        """A wall of the chamber from a to b (along, across), with a doorway around door meters from a."""
        length = math.dist(a, b)
        q = lambda t, z: at(a[0] + (b[0] - a[0]) * t / length, a[1] + (b[1] - a[1]) * t / length, z)               # noqa: E731
        for t0, t1, z0, z1 in ((0, length, 0, H),) if door is None else ((0, door - half, 0, H), (door + half, length, 0, H), (door - half, door + half, h1, H)):
            face_([q(t0, z0), q(t1, z0), q(t1, z1), q(t0, z1)], PALE)
    face_([at(0, -W, 0), at(0, W, 0), at(-L, W, 0), at(-L, -W, 0)], SHADE)
    face_([at(0, -W, H), at(0, W, H), at(-L, W, H), at(-L, -W, H)], PALE)
    far, side = inner
    wall((0, -W), (0, W), W, D)
    wall((-L, -W), (-L, W), None if side else W)
    for s in (-1, 1):
        wall((0, s * W), (-L, s * W), far if s == side else None)
    nrm = (hull(.4, 1) - hull(-.4, 1)).cross(hull(0, 1.5) - hull(0, .5)).normalized()
    nrm = nrm if nrm.dot(d) > 0 else -nrm
    for s0, z0, s1, z1 in ((-D, h0, D, h0), (D, h0, D, h1), (D, h1, -D, h1), (-D, h1, -D, h0)):          # from the chamber through the hull, and the bronze frame round it
        a, b = (hull(e, h) - nrm * .3 for e, h in ((s0, z0), (s1, z1)))
        low = lambda z: 0 if z == h0 else z                                        # noqa: E731
        face_([at(0, s0, low(z0)), at(0, s1, low(z1)), b, a], BRONZE_W, at(.3, 0, 1.1))
        for lift0, lift1, e0, e1 in ((-.3, .06, 0, 0), (.06, .06, 0, .15), (.06, -.08, .15, .15)):
            g = lambda s_, z, e: (s_ + math.copysign(e, s_), z + math.copysign(e, z - 1))                          # noqa: E731
            V = [hull(*g(s0, z0, e0)) + nrm * lift0, hull(*g(s1, z1, e0)) + nrm * lift0, hull(*g(s1, z1, e1)) + nrm * lift1, hull(*g(s0, z0, e1)) + nrm * lift1]
            face_(V, BRONZE_W, hull(0, 1.15) + nrm * (.5 if e1 == e0 == 0 else 4) if e0 == 0 else hull(*g((s0 + s1) / 2 * 4, (z0 + z1 - 2.3) * 4 + 1.15, 0)))
    for s in (-1, 1):                                                              # grips and tether rings within reach all along
        if s != side:
            rod(c, at(-.5, s * (W - .1), 1.05), at(-L + .5, s * (W - .1), 1.05), .025, HAZARD, 10)
        q = hull(s * (D + .34), .35), hull(s * (D + .34), 2.0)
        grip(c, *q, nrm, .16, .021)
        for z in (.16, 2.19):
            eye(c, hull(s * (D + .34), z), nrm, up)
    block(sec, frame(at(-L / 2, 0, H - .01), -up, d), L * .6, .35, .05, LIT, .01, .05)
    LAMPS.append((f"Lamp_Airlock_{n:02d}", at(-L / 2, 0, H - .12), sec, 14, .35, L * .6, None))
    bench = W - .28 if side <= 0 else -W + .28                                     # to pull boots on
    block(sec, frame(at(-L * .5, bench, 0), up, d), 1.7, .42, .46, SHADE, .03, .06)
    hinge = hull(0, 1.15)
    along = (w - nrm * w.dot(nrm)).normalized()
    K = mover(f"AirlockDoor_{n:02d}", sec, hinge, f"Airlock_{n:02d}_Open", steps=((1, Vector()), (10, nrm * .38), (32, nrm * .38 + along * 2.0)))
    M = frame(hinge - nrm * .26, nrm, up)
    k_, face2 = small(K), lambda x, y, h: M @ Matrix.Translation((x, y, h))         # noqa: E731
    block(K, M, 2.22, 1.56, .24, PALE_W, .04, .22, 7)
    block(K, face2(0, 0, .20), 1.96, 1.30, .058, PALE_W, .008, .14, 6)                # the pressed field that stiffens it
    block(K, face2(.45, 0, .22), .56, .56, .055, GUN, .008, .13, 7)
    block(K, face2(.45, 0, .24), .42, .42, .053, GLASS, .010, .10, 7)
    block(K, face2(-.80, 0, .22), .16, 1.1, .055, HAZARD, .004, .03)
    for k in range(12):
        a = T / 12 * (k + .5)
        e = max(abs(cos(a)), abs(sin(a)))
        r_ = .245 / e if e > .90 else .300
        bolt(k_, face2(.45 + r_ * cos(a), r_ * sin(a), .275), .010)
    for x in (-1.04, -.52, 0, .52, 1.04):
        for y in (-.715, .715):
            bolt(k_, face2(x, y, .24), .014)
    grip(k_, face2(-.22, -.34, .258).translation, face2(-.22, .34, .258).translation, nrm, .085)
    sign(k_, frame(face2(-.50, 0, .258).translation, nrm, up.cross(nrm)), "PULL, THEN SLIDE ASIDE", .042)
    across = (hull(1, 1) - hull(-1, 1)).normalized()
    for k in range(7):
        for s in (-1, 1):
            bolt(c, frame(hull(s * (D + .075), .10 + .345 * k) + nrm * .06, nrm, across), .020)
    for k in range(5):
        for z in (-.05, 2.355):
            bolt(c, frame(hull(-.6 + .3 * k, z) + nrm * .06, nrm, across), .020)
    right = up.cross(nrm)
    hand = 1 if right.dot(across) > 0 else -1
    lot = lambda x, z: frame(hull(x * hand, z), nrm, right)                        # noqa: E731
    sign(c, lot(1.52, 1.72), f"AIRLOCK {n}|TWO PEOPLE", .060)
    sign(c, lot(1.52, 1.44), "HOOK ON BEFORE|YOU LET GO", .036)
    E = lot(1.52, 1.02)                                                            # the handle that opens it from outside when nothing else does
    block(c, E @ Matrix.Translation((0, 0, -.02)), .34, .40, .045, GUN, .008, .04)
    block(c, E @ Matrix.Translation((0, 0, .01)), .29, .35, .022, HAZARD, .003, .03)
    grip(c, E @ Vector((-.07, .04, .032)), E @ Vector((.07, .04, .032)), nrm, .07, .014, GUN)
    sign(c, E @ Matrix.Translation((0, -.115, .032)), "RESCUE|PULL AND TURN", .024)
    V_ = lot(1.52, .55)                                                            # air, power and voice for a suit that waits
    block(c, V_ @ Matrix.Translation((0, 0, -.02)), .36, .20, .06, SHADE, .008, .03)
    for x in (-.09, .09):
        rev(c, [(.062, .03), (.062, .058), (.052, .070), (.045, .070), (.045, .050), (0, .050)], V_ @ Matrix.Translation((x, .02, 0)), [BRONZE, BRONZE, BRONZE, DARK, DARK], 24)
    sign(c, V_ @ Matrix.Translation((0, -.068, .040)), "AIR      POWER", .020)
    body = lambda name, pts, ride="": BODIES.append((name, sec, ride, np.array([tuple(p) for p in pts])))          # noqa: E731
    body(f"Collision_AirlockDoor_{n:02d}", [M @ Vector((x, y, z)) for x in (-1.1, 1.1) for y in (-.78, .78) for z in (0, .25)], K[1])
    i_at, i_out, i_along = (at(-L - .13, 0, 1.13), d, w) if not side else (at(-far, side * (W + .13), 1.13), -w * side, d)
    K = mover(f"AirlockInnerDoor_{n:02d}", sec, i_at, f"Airlock_{n:02d}_Inner_Open", steps=((1, Vector()), (26, i_along * 1.28)))
    M = frame(i_at - i_out * .06, i_out, up)
    block(K, M, 2.24, 1.34, .12, PALE, .02, .05)
    block(K, M @ Matrix.Translation((.45, 0, -.016)), .5, .34, .152, GLASS, .01, .08)
    body(f"Collision_AirlockInnerDoor_{n:02d}", [M @ Vector((x, y, z)) for x in (-1.12, 1.12) for y in (-.67, .67) for z in (0, .12)], K[1])
    for k, (tag, m) in enumerate((("Safe", GO), ("Unsafe", OFF))):                 # green: the air is good. Red: it is not
        for M in (frame(at(-.01, (-.35, .35)[k], 2.39), -d, up), frame(hull(-hand * (D + .62), 1.45 + .22 * k) - nrm * .02, nrm, up)):
            block((sec, f"Airlock_{n:02d}_Light_{tag}"), M, .11, .34, .07, m, .015, .04)
    for k in range(2):                                                             # a rack for each of the two suits
        r_side = -1 if side <= 0 else 1
        M = frame(at(-L / 2 + .6 - 1.2 * k, r_side * W, 0), w * -r_side, up)
        block(sec, M @ Matrix.Translation((1.1, 0, 0)), 2.1, .9, .06, SHADE, .01, .05)
        for z in (.5, 1.62):
            rod(sec, M @ Vector((z, -.38, .05)), M @ Vector((z, .38, .05)), .03, GUN, 8)
        mark(f"SuitRack_{2 * n - 1 + k:02d}", M @ Vector((0, 0, .42)), w * -r_side, sec)
    mark(f"Airlock_{n:02d}", hull(0, 1.1), nrm, sec)
    mark(f"Interact_Airlock_{n:02d}", at(-.4, W if side <= 0 else -W, 1.4), w * (-1 if side <= 0 else 1), sec)
    s = 1 if side <= 0 else -1
    block(sec, frame(at(-.4, s * W, 1.4), w * -s, up), .34, .26, .05, SHADE, .01, .03)
    block(sec, frame(at(-.4, s * (W - .045), 1.43), w * -s, up), .16, .18, .024, FIELD, .002, .02)
    bx = lambda name, o0, o1, s0, s1, z0, z1: body(f"Collision_Airlock_{n:02d}_{name}", [at(o, s, z) for o in (o0, o1) for s in (s0, s1) for z in (z0, z1)])     # noqa: E731
    bx("Floor", -L, .6, -W, W, -.25, 0), bx("Roof", -L, 0, -W, W, H, H + .2)
    for s in (-1, 1):
        if s == side:
            bx("Side_a", -far + .6, 0, *sorted((s * W, s * (W + .2))), 0, H), bx("Side_b", -L, -far - .6, *sorted((s * W, s * (W + .2))), 0, H), bx("Side_c", -far - .6, -far + .6, *sorted((s * W, s * (W + .2))), h1, H)
        else:
            bx(f"Wall_{'P' if s > 0 else 'S'}", -L, 0, *sorted((s * W, s * (W + .2))), 0, H)
        bx(f"Front_{'P' if s > 0 else 'S'}", 0, .5, *sorted((s * D, s * W)), 0, H)
    bx("Front_Top", 0, .5, -D, D, h1, H)
    if side:
        bx("Back", -L - .2, -L, -W, W, 0, H)
    else:
        bx("Back_P", -L - .2, -L, .6, W, 0, H), bx("Back_S", -L - .2, -L, -W, -.6, 0, H), bx("Back_Top", -L - .2, -L, -.6, .6, h1, H)


# ---------------------------------------------------------------- the threshold
def face(key, M, poly, cells, colors, skip=lambda x, y: False):
    """A flat face of plates with any outline, cut along a grid: cells is (x lines, y lines)."""
    for i, (x0, x1) in enumerate(zip(cells[0], cells[0][1:])):
        for j, (y0, y1) in enumerate(zip(cells[1], cells[1][1:])):
            if not skip((x0 + x1) / 2, (y0 + y1) / 2):
                p = clip(poly, x0, x1, y0, y1)
                if len(p) > 2:
                    panel(key, M, p, colors(i, j))


def threshold():
    """The beam that the hall stands on. The ways to the cargo bay and to the outer collar run inside it."""
    n, N = 26, 20
    X = [-95.4 + 194.4 * i / n for i in range(n + 1)]
    for i, (x0, x1) in enumerate(zip(X, X[1:])):
        mid = (x0 + x1) / 2
        sec = sill_section(mid)
        for k in range(N):
            u0, u1 = (k - .5) / N, (k + .5) / N
            uc = k / N
            p = sill(uc, mid)
            if math.hypot(p.x, p.y) < R - 9 and p.z > -27:
                continue
            holes, kind, lit = [], "stores", [False, False]
            if k in (0, N // 2) and 44 < abs(mid) < 84:                            # duty quarters behind the middle of both faces: whoever mans the berths sleeps here
                hi, lo, d = table(SILL, mid, 7)
                per = 1 / (sill(uc + 1e-3, mid) - sill(uc - 1e-3, mid)).length * 2e-3
                kind, lit = "pair", [rnd.random() < .7, rnd.random() < .7]
                for x in home("pair", mid, 1.0):
                    holes.append((uc - .5 * per, uc + .5 * per, x - .3, x + .3, GLASSES(lit[x > mid])))
                s = 1 if p.y > 0 else -1
                zc = p.z
                LAYOUT.append(dict(at=p, out=Vector((0, s, 0)), kind=kind, n=4, lit=lit, sec=sec, f=zc - 1.5, top=zc + 1.4, a=(x0, x1), place=lambda x, z, q, s=s: Vector((x, s * (table(SILL, x, 7)[2] * .985 - .5 - q), z))))
            plate(sec, sill, (u0, u1), (x0, x1), BLUE if k in (2, 8, 12, 18) else PEARL if random.Random(f"t{i}{k}").random() < .86 else PALE, (mid, 0, -14), holes, step=1.2 if abs(mid) < 42 else 2.3,
                  skip=lambda q: math.hypot(q.x, q.y) < rho(q.z) - 1.3 and q.z > -28.6 or in_post(q, -.5))
    for x in (-62, 64):                                                            # frames, where the beam's bulkheads are
        pts = [sill(i / 72, x) for i in range(73)]
        mid = Vector((x, 0, -14))
        beam(sill_section(x), pts, [(p - mid).normalized() for p in pts], 1.3, .55, PALE, .12)
        pts = [q + (q - mid).normalized() * .5 for q in pts[5:] + pts[1:6]]
        beam(sill_section(x), pts, [(p - mid).normalized() for p in pts], .4, .25, BRONZE, .05, .1)
    for u in (.15, .35):                                                           # the walk on top, for repairs: a rail on either side
        for x0, x1 in ((-93, -64.5), (-59.5, -38), (38, 61.5), (66.5, 94)):
            q = [x0 + (x1 - x0) * i / 8 for i in range(9)]
            rail(sill_section((x0 + x1) / 2), [sill(u, x) for x in q], [Vector((0, 0, 1))] * 9, .25, 2.2)
    tip()


def tip():
    """The threshold's free end. Nothing stands on it: there is no post for a door to close against. The outer collar reaches out from it."""
    sec = "Threshold_Tip"
    w = WAYS["starboard"]
    hi, lo, d = -4.3, -15.2, 11.5
    hi, lo, d = table(SILL, -95.4, 7)
    M = frame((-HUB1, 0, 0), w, (0, 1, 0))
    up = 1 if (M.to_3x3() @ Vector((0, 1, 0))).z > 0 else -1
    poly = [(square(i / 48)[0] * (d - .5), up * ((hi + lo) / 2 + square(i / 48)[1] * ((hi - lo) / 2 - .5))) for i in range(48)]
    face(sec, M, poly, ((-20, -7.8, -4.2, 4.2, 7.8, 20), sorted(up * z for z in (-30, -13.6, -5.2, 5))), lambda i, j: BLUE if i in (0, 4) else PEARL, lambda x, y: -13.6 < y * up < -5.2 and (abs(x) < 4.2 or 4.2 < (M @ Vector((x, 0, 0))).y < 7.8))
    ring = [Vector((-HUB1, square(i / 72)[0] * d, (hi + lo) / 2 + square(i / 72)[1] * (hi - lo) / 2)) for i in range(73)]
    beam(sec, ring, [Vector((0, p.y, p.z - (hi + lo) / 2)).normalized() for p in ring], 1.1, .45, BRONZE, .1, .7)
    pier()
    hole = (5.2, 6.8, -10.57, -8.32)                                               # the airlock's door, and the plates round it
    for y0, y1, z0, z1 in ((4.2, hole[0], -13.6, -5.2), (hole[1], 7.8, -13.6, -5.2), (hole[0], hole[1], -13.6, hole[2]), (hole[0], hole[1], hole[3], -5.2)):
        q = [M.inverted() @ Vector((-HUB1, y, z)) for y, z in ((y0, z0), (y1, z0), (y1, z1), (y0, z1))]
        panel(sec, M, [(p.x, p.y) for p in q], PEARL)
    airlock(sec, 2, lambda side, z: Vector((-HUB1, 6.0 + side, z - 10.6)), (-94.2, 6.0, -10.6), w, 4.6, 1.8, (2.3, 1))
    for s in (-1, 1):
        q = Vector((-90, s * (table(SILL, -90, 7)[2]), -9.7))
        TURRETS.append((q, Vector((0, s, 0)), sec))
        node_light(sec, Vector((-84, s * table(SILL, -84, 7)[2], -10.3)), (0, s, 0))


def pier():
    """The outer collar, for a ship that is too large for the berths."""
    w = WAYS["starboard"]
    road = Road(w, -TUBE_Z)
    sec = "Pier"
    m = frame(road.at(HUB1, 0, 0), w, (0, 0, 1))
    for x0, x1, y0, y1 in ((-4.2, 4.2, 2.9, 4.2), (-4.2, 4.2, -4.2, -2.9), (-4.2, -2.9, -2.9, 2.9), (2.9, 4.2, -2.9, 2.9)):
        panel("Threshold_Tip", m, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], SHADE)
    rev(sec, [(3.9, -.2), (3.9, .15), (3.4, .5), (2.7, 1.1), (2.25, 2.0), (2.05, 3.0)], m, [BRONZE, PEARL, PEARL, PEARL, PEARL], 48)
    tube(sec, road, HUB1 + 3.0, PIER - 1.1, False, r=1.95, step=3.3)
    for x in (100.4, 104.0):
        hoop(sec, road, x, 1.95, SHADE, .35)
    port(sec, 5, road.at(PIER - .95, 0, 0), w)
    for a in range(30, 360, 60):
        rev((sec, "Pier_GuideLights"), [(.16, 0), (.16, .1), (.1, .15), (0, .16)], frame(road.at(PIER - 2.4, a, 2.1), road.at(0, a, 1) - road.at(0, a, 0)), LAMP, 12)


# ---------------------------------------------------------------- the post and the lintel
def gate():
    """The post, from the reactor up to the head that carries the lintel."""
    N = 20
    cuts = [-78, -66, -55, -44, -34, -24, -14.5, -4.5, 5.5, 15.5, 26]
    for a, b in zip([26, 88, 150, 212, 262], [88, 150, 212, 262, HEAD]):
        n = round((b - a) / 9.4)
        cuts += [a + (b - a) * (i + 1) / n for i in range(n)]
    drum = lambda q: q.x > POST_X and math.hypot(q.y, q.z) < HUB_R - .6            # noqa: E731
    way = lambda q: q.x < POST_X and abs(q.y) < 9 and -20 < q.z < -4.9             # noqa: E731
    for s0, s1 in zip(cuts, cuts[1:]):
        mid = (s0 + s1) / 2
        c, t, inward = spine(mid)
        sec = post_section(mid)
        for k in range(N):
            uc = k / N
            holes, kind, lit = [], "stores", [False, False]
            if k in (0, 1, 19) and 30 < mid < 210:                                 # workshops, stores and watch rooms look into the doorway, on two decks in every plate
                per = .1 / (post(uc + .05 / 40, mid) - post(uc - .05 / 40, mid)).length / 40
                if random.Random(f"w{mid}{k}").random() < .62:
                    for z in (mid - 2.3, mid + 2.3):
                        on = rnd.random() < .6
                        for o in (-1.9, -.65, .65, 1.9):
                            holes.append((uc + (o - .48) * per, uc + (o + .48) * per, z - .55, z + .55, GLASSES(on)))
                        w, b = table(POST, z)
                        p = post(uc, z)
                        LAYOUT.append(dict(at=p, out=Vector((-1, 0, 0)), kind="work", n=4, lit=[on, on], sec=sec, f=z - 1.5, top=z + 1.4, a=(p.y - 3.4, p.y + 3.4), place=lambda y, h, q, x=p.x: Vector((x + .55 + q, y, h))))
            tone = BLUE if (k in (4, 6, 14, 16) and 30 < mid < 212) or 262 < mid < 274 else PEARL if random.Random(f"p{mid}{k}").random() < .86 else PALE
            near = any(drum(post(uc + i / 10 / N, s0 + (s1 - s0) * j / 10)) for i in range(-5, 6) for j in range(11))      # cut finely where the cargo bay's ring covers the cut
            plate(sec, post, (uc - .5 / N, uc + .5 / N), (s0, s1), tone, c, holes, step=1.3 if near else 2.6, gap=.06, edge=.09, skip=lambda q: drum(q) or way(q) or in_sill(q, -.6) and q.z > -40)
    for s in (-24, 26, 88, 150, 212, 262, 344):                    # frames at the bulkheads. The leaf's rails run on from them
        c = spine(s)[0]
        pts = [post(i / 96, s) for i in range(97)]
        if s > -24:
            beam(post_section(s + .1), pts, [(p - c).normalized() for p in pts], 2.2, .8, PALE, .15)
            pts = [q + (q - c).normalized() * .75 for q in pts[5:] + pts[1:6]]
            beam(post_section(s + .1), pts, [(p - c).normalized() for p in pts], .7, .3, BRONZE, .06, .1)
    for u in (.125, .375, .625, .875):                                             # one rib on each corner carries the lintel's load down to the reactor
        seg = [(a + .8, b - .8) for a, b in zip([-77, 26, 88, 150, 212], [-25, 88, 150, 212, 262])]
        for a, b in seg:
            n = max(6, round((b - a) / 6))
            S = [a + (b - a) * i / n for i in range(n + 1)]
            pts = [post(u, s) for s in S]
            outs = [out_of(post, u, s, spine(s)[0]) for s in S]
            beam(post_section((a + b) / 2), pts, outs, 1.5, .7, PALE, .15)
            q = [p + o * .6 for p, o in zip(pts, outs)]
            q[0], q[-1] = q[0].lerp(q[1], .03), q[-1].lerp(q[-2], .03)
            beam(post_section((a + b) / 2), q, outs, .5, .35, BRONZE, .06, .1)
    loop = lambda k, z: [spine(z)[0] + (post(i / 64, HEAD) - spine(HEAD)[0]) * k for i in range(64)]      # noqa: E731
    solid("Corner", [loop(1.0, HEAD - .4), loop(1.05, HEAD), loop(1.05, HEAD + 1.6), loop(.95, HEAD + 2.4), loop(.72, HEAD + 2.6), loop(.72, HEAD + 5.2), loop(.66, HEAD + 6), loop(.3, HEAD + 6.4)], [BRONZE, PALE, PALE, PEARL, SHADE, BLUE, PALE])
    post_armor()
    lintel()
    heel()
    moved(port_gate, Matrix.Translation((BAY_X, 0, 0)))
    moved(dish, frame(post(.5, 62) + Vector((.9, 0, 0)), (1, 0, 0), (0, 0, 1)) @ Matrix.Scale(1.9, 4))
    moved(sensors, Matrix.Translation((POST_X, 0, HEAD + 6.2)) @ Matrix.Scale(1.7, 4) @ Matrix.Translation((0, 0, -40.4)))
    moved(reactor, Matrix.Translation((POST_X, 0, -78)) @ Matrix.Scale(1.62, 4) @ Matrix.Translation((0, 0, 31.9)))
    for s, u in ((-50, .25), (-50, .75), (-50, .5), (236, .25), (236, .75), (300, .25), (300, .75)):
        node_light(post_section(s), post(u, s), out_of(post, u, s, spine(s)[0]))
    for s, u in ((-62, .25), (-62, .75), (318, .25), (318, .75)):
        TURRETS.append((post(u, s), out_of(post, u, s, spine(s)[0]), post_section(s)))
    i = 80
    for s in (-18, -8, 2, 12, 22, 217, 226, 236, 246, 256):                       # lifeboats aft, above and below the water tanks
        for u in (.25, .295, .205):
            if (s, u) != (236, .25):
                i += 1
                hatch(post_section(s), i, post(u, s), out_of(post, u, s, spine(s)[0]))
    assert i == 109, i
    for u in (.17, .33, .69):                                                      # handholds, from the threshold up to the tip
        for a, b in zip([27.5, 89.5, 151.5, 213.5], [86.5, 148.5, 210.5, 259]):
            n = round((b - a) / 5)
            S = [a + (b - a) * k / n for k in range(n + 1)]
            if not (u > .6 and a < 200):
                rail(post_section((a + b) / 2), [post(u, s) for s in S], [out_of(post, u, s, spine(s)[0]) for s in S], .25, 2.5)
    for k, (s, u) in enumerate(((-70, .0), (-70, .5), (349, .25), (349, .75))):
        p, o = post(u, s), out_of(post, u, s, spine(s)[0])
        thruster(post_section(s), 5 + k, p + o * .1, o)


def girder(key, a, b, n, w, t, mat, c=.45):
    """A strong member from a to b, beveled all round. n: the direction it faces, w: its width across that, t: its thickness."""
    a, b, n = Vector(a), Vector(b), Vector(n).normalized()
    u = (b - a).cross(n).normalized()
    c = min(c, w / 4, t / 4)
    q = [(-w / 2 + c, -t / 2), (w / 2 - c, -t / 2), (w / 2, -t / 2 + c), (w / 2, t / 2 - c), (w / 2 - c, t / 2), (-w / 2 + c, t / 2), (-w / 2, t / 2 - c), (-w / 2, -t / 2 + c)]
    solid(key, [[p + u * x + n * y for x, y in q] for p in (a, b)], mat)


def gusset(key, at, n, r, t):
    """A plate that joins members, held by bolts round a pin."""
    shared(key, f"Joint_{r * 100:.0f}", frame(at, n, (0, 0, 1)), lambda K: gusset_shape(K, round(r, 2), t))


def gusset_shape(key, r, t):
    M = Matrix()
    c = .35
    q = lambda k: [(k * cos(T / 8 * (i + .5)), k * sin(T / 8 * (i + .5))) for i in range(8)]      # noqa: E731
    solid(key, [[M @ Vector((*p, h)) for p in q(k)] for k, h in ((r, -t), (r, -c), (r - c, 0))], PALE)
    rev(key, [(r * .34, -.05), (r * .34, .25), (r * .26, .45), (r * .12, .45), (r * .1, .3), (0, .3)], M, [BRONZE, BRONZE, BRONZE, DARK, DARK], 28)
    for i in range(12):
        a = T / 12 * i
        p = Vector((r * .68 * cos(a), r * .68 * sin(a), -.05))
        rev(key, [(.24, 0), (.24, .27), (.19, .32), (0, .32)], M @ Matrix.Translation(p), BRONZE, 10)


def shells(part, P, runs, lift=(.45, 1.9), pick=None):
    """Armor: thick plates in courses, each lying over the edge of the next. runs: (u0, u1, v0, v1, material, section)."""
    for u0, u1, v0, v1, m, sec in runs:
        um, vm = (u0 + u1) / 2, (v0 + v1) / 2
        e = 1e-3
        L = lambda u, v, u0=u0, u1=u1: P(u, v, lift[0] + (lift[1] - lift[0]) * (u - u0) / (u1 - u0))             # noqa: E731
        plate(sec, L, (u0, u1), (v0, v1), m, P(um, vm, -40), gap=.02, deep=1.25, edge=.26, step=5.0,
              worn=3 * min(1, um / edge_t(vm)) ** 2 if sec.startswith("Leaf") else 0)     # toward the leaf's edge, which meets what drifts by first, plates are older
        lu = (P(um + e, vm, 0) - P(um - e, vm, 0)).length / (2 * e)
        for u in (u0 + 1.5 / lu, u1 - 1.5 / lu):                                   # keepers, which let one plate go and take a new one
            for v in (v0 + 1.5, v1 - 1.5):
                p = L(u, v)
                n = (P(u, v, 1) - P(u, v, 0)).normalized()
                block(sec, frame(p - n * .02, n, (0, 0, 1)), 1.5, .8, .3, BRONZE if m != BLUE else PALE, .07, .15)
        wide, high = (u1 - u0) * lu, v1 - v0
        if wide < 9 or high < 7:
            continue
        a = (L(um + e, vm) - L(um - e, vm)).normalized()
        n = (P(um, vm, 1) - P(um, vm, 0)).normalized()
        n = (n - a * n.dot(a)).normalized()
        number = int(abs(P(um, vm, 0).y) * 3 + vm * 7) % 900 + 100                 # every plate has its own number, as it has its own place
        s = 1 if Vector((0, 0, 1)).cross(n).dot(a) > 0 else -1                     # which way the writing runs
        at = lambda x, y: L(um + s * x / lu, vm + y)                               # noqa: E731,B023
        out = lambda x, y: (P(um + s * x / lu, vm + y, 1) - P(um + s * x / lu, vm + y, 0)).normalized()                                   # noqa: E731,B023
        text(sec, None, f"{number}", 1.1, DARK if m != BLUE else WHITE_PAINT, lambda x, y, h: at(x - wide / 2 + 5.2, y - high / 2 + 1.5) + out(x - wide / 2 + 5.2, y - high / 2 + 1.5) * h)      # noqa: B023
        for x in (-.22, .22):                                                      # eyes to lift it by
            p = at(wide * x, high / 2 - 1.5)
            rev(sec, [(.55, -.05), (.55, .1), (.4, .16), (.3, .16), (.26, .04), (0, .04)], frame(p, n), [SHADE, SHADE, SHADE, DARK, DARK], 12)
        if number % 3 == 0:                                                        # a hatch to what lies behind
            M = frame(at(wide * .18, -high * .12), n, a * s)
            block(sec, M @ Matrix.Translation((0, 0, -.05)), 3.2, 2.2, .25, SHADE, .06, .3)
            block(sec, M @ Matrix.Translation((0, 0, .15)), 2.7, 1.7, .12, PALE, .04, .2)
            for y in (-.5, .5):
                block(sec, M @ Matrix.Translation((1.05, y, .25)), .5, .16, .1, BRONZE, .03, .05)
        elif number % 3 == 1:                                                      # slots that let the heat of the structure out
            for k in range(5):
                block(sec, frame(at(wide * .2 + (k - 2) * .62, -high * .1), n, a * s) @ Matrix.Translation((0, 0, -.05)), .3, 2.4, .22, DARK, .03, .1)


def post_armor():
    """The side away from the harbor wears the same armor as the leaf."""
    def P(u, z, d):
        return post(u, z) + out_of(post, u, z, spine(z)[0]) * d
    R_ = random.Random(4)
    runs = []
    for a, b in ((27.6, 86.4), (89.6, 148.4), (151.6, 210.4), (213.6, 260.4)):
        H_ = b - a
        cuts = [0, *sorted(R_.sample((.27, .36, .62, .72), 2)), 1]
        if cuts[2] - cuts[1] < .2:
            cuts = [0, .36, .72, 1]
        for k, (p, q) in enumerate(zip(cuts, cuts[1:])):
            z0, z1 = a + H_ * p + .25, a + H_ * q - .25
            m = .5 + R_.choice((-.035, .03, .0))
            if 45 < (z0 + z1) / 2 < 76:                                            # the great dish stands here
                continue
            for u0, u1 in ((.395, m), (m, .605)):
                runs.append((u0 + .0008, u1 - .0008, z0, z1, BLUE if (k + int(a)) % 5 == 0 else PEARL if R_.random() < .8 else PALE, post_section((z0 + z1) / 2)))
    shells(None, P, runs, (.35, 1.4))
    for z in range(40, 84, 6):                                                     # the lit way up to the dish
        for y in (-11, 11):
            p = Vector((POST_X + table(POST, z)[0] * .985, y, z))
            block(post_section(z), frame(p, (1, 0, 0), (0, 0, 1)), 1.2, .5, .4, SHADE, .05, .1)
            block((post_section(z), f"{ID[post_section(z)]}_WayLight"), frame(p + Vector((.34, 0, 0)), (1, 0, 0), (0, 0, 1)), .9, .22, .14, LAMP, .02, .05)
    # the name, where a pilot reads it on the way in to the cargo bay, clear of the armor
    M = frame((POST_X + 30.6, 0, 35.0), (1, 0, 0), (0, 1, 0))
    panel("Post_Lower", M, [(-16.5, -3.1), (16.5, -3.1), (16.5, 3.1), (-16.5, 3.1)], BLUE, 2.9, .02, .25)
    text("Post_Lower", M @ Matrix.Rotation(0, 4, "Z"), "OPEN DOOR", 3.3, WHITE_PAINT)


def lintel():
    """Two frames of deep girders carry approach control out over the harbor, 150 m from the post, with the tugs' berths beneath and their crews' quarters within."""
    root = lambda x: "Lintel_Root" if x > 26 else "Lintel_Tip"                     # noqa: E731
    Y = Vector((0, 1, 0))
    for side, run in ((1, ARMS), (-1, TAIL)):
        for (x0, w0), (x1, w1) in zip(run, run[1:]):
            sec = root((x0 + x1) / 2) if side > 0 else "Corner"
            (t0, b0), (t1, b1) = chord(x0), chord(x1)
            for s in (-1, 1):
                y, n = s * WEB, Y * s
                over = (x1 - x0) * .012
                girder(sec, (x0 - over, y, t0), (x1 + over, y, t1), n, 1.25 * w0, 5.2, PEARL)
                girder(sec, (x0 - over, y, b0), (x1 + over, y, b1), n, 1.25 * w0, 5.2, PEARL)
                girder(sec, (x0 - over, y + s * .1, t0 + w0 * .30), (x1 + over, y + s * .1, t1 + w0 * .30), n, .9, 5.3, BLUE, .1)
                girder(sec, (x0, y, b0), (x1, y, t1), n, w0, 4.0, PALE)            # the leaning members push back towards the post
                girder(sec, (x1, y, b1), (x1, y, t1), n, .85 * w0, 4.4, PEARL)
                M = frame((0, y + s * .6, 0), n, (1, 0, 0))                       # armored webs close the bays. In the deep part the lower half stays open, for the fuel lines and the tugs' crews
                up = 1 if (M.to_3x3() @ Vector((0, 1, 0))).z > 0 else -1
                fills = [[(x0, t0), (x1, t1), (x0, b0)]] + ([[(x1, t1), (x1, b1), (x0, b0)]] if x1 < 20 or side < 0 else [])
                for j, tri in enumerate(fills):
                    mid = sum((Vector(p) for p in tri), Vector((0, 0))) / 3
                    for f, h, m in ((.96, 0, SHADE), (.58, .7, BLUE if j == 0 and side > 0 and x0 > 20 else PEARL)):
                        c = [mid + (Vector(p) - mid) * f for p in tri]
                        panel(sec, M @ Matrix.Translation((0, 0, h)), [(p.x * (M.to_3x3() @ Vector((1, 0, 0))).x, p.y * up) for p in c], m, .8 if h else 1.0, .02, .3)
                for x, t, b, w in ((x1, t1, b1, w1),) + (((x0, t0, b0, w0),) if x0 in (100, 144) else ()):
                    for z in (t, b):
                        gusset(sec, (x, y + s * 2.9, z), n, 1.05 * w, 1.6)
                for z in (t1, b1):
                    girder(sec, (x1, -WEB + 2, z), (x1, WEB - 2, z), (1, 0, 0), 2.6, 2.6, PALE)
            # the deck on top: plates between the frames, a walk with rails and lights
            m = max(2, round(abs(x1 - x0) / 7))
            for i in range(m):
                xa, xb = sorted((x0 + (x1 - x0) * i / m, x0 + (x1 - x0) * (i + 1) / m))
                T_ = lambda x, v: Vector((x, v, chord(x)[0] + 1.1))                # noqa: E731
                for v0, v1, c in ((-8.9, -3, PEARL), (-3, 3, SHADE), (3, 8.9, PEARL)):
                    plate(sec, T_, (xa, xb), (v0, v1), c, ((xa + xb) / 2, 0, 250), step=4)
            xs = [x0 + (x1 - x0) * i / 6 for i in range(7)]
            for v in (-2.7, 2.7):
                rail(sec, [Vector((x, v, chord(x)[0] + 1.1)) for x in xs], [Vector((0, 0, 1))] * 7, 1.1, 2.0)
            for x in xs[::2]:
                block((sec, f"{ID[sec]}_WayLight"), frame((x, 0, chord(x)[0] + 1.08), (0, 0, 1), (1, 0, 0)), 1.5, .3, .1, LAMP, .02, .05)
    for x, d in ((96.5, -1), (147.5, 1)):                                          # the collars where it passes through the head
        t, b = chord(x)
        for s in (-1, 1):
            girder("Corner", (x, s * 16.6, b - 7.5), (x, s * 16.6, t + 7.5), (1, 0, 0), 5.0, 5.4, PALE, .7)
        for z in (b - 6.6, t + 6.6):
            girder("Corner", (x, -18.9, z), (x, 18.9, z), (1, 0, 0), 5.2, 5.6, PALE, .7)
            girder("Corner", (x + d * 2.7, -17.0, z), (x + d * 2.7, 17.0, z), (1, 0, 0), 1.2, .6, BRONZE, .1)
    # inside the frames: the tube with the way out to approach control and the crews' quarters along it
    c = lambda x: Vector((x, 0, sum(chord(x)) / 2 + 2 - 3 * min(1, max(0, (100 - x) / 131))))      # noqa: E731
    TR = 6.3
    Q = lambda x, a: c(x) + Vector((0, TR * cos(rad(a)), TR * sin(rad(a))))       # noqa: E731
    n = 22
    for i in range(n):
        xa, xb = 97 - 129 * (i + 1) / n, 97 - 129 * i / n
        mid = (xa + xb) / 2
        for k in range(12):
            a = 30 * k
            holes = []
            if k in (0, 6) and i not in (0, 6, 7, 13, 21):
                lit = random.Random(f"crew{i}{k}").random() < .6
                per = 57.2958 / TR
                e = .5 if k == 0 else -.5
                for o in (-1.9, -.65, .65, 1.9):
                    holes.append((mid + o - .48, mid + o + .48, a + (e - .55) * per, a + (e + .55) * per, GLASSES(lit)))
            plate(root(mid), Q, (xa, xb), (a - 15, a + 15), BLUE if k in (2, 10) else PEARL if k % 2 else PALE, c(mid), holes, step=3)
    for i in range(8):
        x = 93 - 17 * i
        rev(root(x), [(TR - .1, -.7), (TR + .5, -.55), (TR + .5, .55), (TR - .1, .7)], frame(c(x), (-1, 0, 0), (0, 1, 0)), BRONZE if i % 2 else PALE, 48)
    for j, ((x0, w0), (x1, w1)) in enumerate(zip(ARMS[:4], ARMS[1:])):             # the tugs' fuel, in the deep part, under the tube
        m = (x0 + x1) / 2
        z = (c(m).z - TR + chord(m)[1]) / 2 + .6
        r = min(3.9, (c(m).z - TR - chord(m)[1]) / 2 - 1.2)
        if r > 2:
            for y in (-4.3, 4.3):
                tank(root(m), (x0 - 4.5, y, z), (x1 + 4.5, y, z), r, BLUE if j % 2 else WARM)
    for y in (-5.6, 5.6):                                                          # the trim water in the tail
        for z, r in ((314, 5.0), (297, 5.0)):
            tank("Corner", (147, y, z), (178 if z > 300 else 168, y, z), r, BLUE)
    w, t, b = TAIL[-1][1], *chord(TAIL[-1][0])
    panel("Corner", frame((TAIL[-1][0] + 2.6, 0, (t + b) / 2), (1, 0, 0), (0, 1, 0)), [(-13, -(t - b) / 2 - 2), (13, -(t - b) / 2 - 2), (13, (t - b) / 2 + 2), (-13, (t - b) / 2 + 2)], BLUE, 2.5, .02, .4)
    lamp("Corner", (TAIL[-1][0] + 2.5, 0, (t + b) / 2), (1, 0, 0), RED)
    # below: two rails for the cradles, the tugs, and the floodlights that light whoever lies in the harbor
    for (x0, w0), (x1, w1) in zip(ARMS, ARMS[1:]):
        sec = root((x0 + x1) / 2)
        for y in (-5.2, 5.2):
            girder(sec, (x0, y, chord(x0)[1] - 1.6), (x1, y, chord(x1)[1] - 1.6), (0, 1, 0), 1.3, .9, BRONZE, .15)
        for s in (-1, 1):
            M = frame(((x0 + x1) / 2, s * WEB, chord((x0 + x1) / 2)[1] - w0 * .625 + .15), (0, -s * .25, -1), (1, 0, 0))
            block(sec, M, 6.0, 2.6, .8, SHADE, .1, .3)
            block((sec, f"{ID[sec]}_Floodlight"), M @ Matrix.Translation((0, 0, .62)), 5.0, 1.7, .25, LAMP, .05, .2)
    for i, x in enumerate((61.5, 37.5, 15.5, -5)):
        z = chord(x)[1]
        sec = root(x)
        girder(sec, (x, -7.6, z - 2.8), (x, 7.6, z - 2.8), (0, 0, 1), 3.4, 1.5, PALE, .2)
        for y in (-3.4, 3.4):
            for s in (-1, 1):
                girder(sec, (x + s * 1.3, y, z - 3.2), (x + s * 2.9, y, z - 6.2), (0, 1, 0), .6, .8, BRONZE, .1)
                girder(sec, (x + s * 2.9, y, z - 6.0), (x + s * 2.5, y, z - 8.2), (0, 1, 0), .55, .8, BRONZE, .1)
        rod(sec, (x, 0, z - 3.4), (x, 0, z - 5.4), 1.1, SHADE, 24)                  # the crew climbs down through here
        moved(lambda i=i, sec=sec: tug(sec, i + 1), Matrix.Translation((x, 0, z - 8.0)) @ Matrix.Rotation(T / 2 * (i % 2), 4, "Z"))
    watch()


def tank(key, a, b, r, band):
    a, b = Vector(a), Vector(b)
    L = round((b - a).length, 1)
    M = frame(a, b - a, (0, 0, 1) if abs((b - a).z) < .5 * L else (0, 1, 0))
    shared(key, f"Tank_{NAMES[band].split()[-1].title()}_{r * 20:.0f}_{L * 10:.0f}", M, lambda K: tank_shape(K, L, r, band))


def tank_shape(key, L, r, band):
    M = Matrix()
    D = [(r * sin(rad(t)), r * .7 * (1 - cos(rad(t)))) for t in (0, 18, 36, 54, 72, 90)]
    rev(key, [*D, (r, L * .42), (r, L * .58), *[(x, L - h) for x, h in reversed(D)]], M, [PALE] * len(D) + [band] + [PALE] * len(D), 40)
    for h in (r * .8, L * .42, L * .58, L - r * .8):
        rev(key, [(r - .05, h - .3), (r + .18, h - .22), (r + .18, h + .22), (r - .05, h + .3)], M, BRONZE, 32)


def tug(sec, n):
    """A harbor tug: two people, a pushing bow and far more thrust than she needs. She looks to the bow, -Y, and hangs from her back."""
    N = f"Tug_{n:02d}"
    K = (sec, N)
    F = frame((0, 0, 0), (0, -1, 0), (0, 0, 1))
    rev(K, [(0, -5.2), (1.7, -5.2), (2.3, -4.6), (2.6, -3.4), (2.6, 1.0), (2.45, 2.4), (2.0, 3.6), (1.9, 4.0), (0, 4.0)], F, [SHADE, SHADE, PEARL, PEARL, BLUE, PEARL, PEARL, SHADE], 40)
    rev(K, [(1.5, 3.9), (1.9, 4.6), (2.6, 5.0), (2.6, 5.7), (2.2, 6.0), (1.7, 5.8), (1.5, 5.0), (0, 5.0)], F, [SHADE, PALE, DARK, DARK, DARK, SHADE, SHADE], 40)      # the bow: a soft ring to push with
    block(K, frame((0, -1.6, 2.0), (0, -.22, 1), (0, 1, 0)), 3.6, 3.0, 1.6, PEARL, .25, .6)        # the cab
    for x, w in ((-.72, 1.2), (.72, 1.2)):
        block(K, frame((x, -3.42, 2.75), (0, -1, .1), (1, 0, 0)), w, 1.0, .12, LIT, .03, .12)
    for s in (-1, 1):
        block(K, frame((s * 1.48, -1.7, 2.75), (s, 0, 0), (0, 1, 0)), 1.5, .9, .1, LIT, .03, .12)
        E = frame((s * 3.7, 2.2, -.2), (0, 1, 0), (0, 0, 1))                       # an engine on either side
        girder(K, (s * 2.2, 1.9, 0), (s * 3.3, 1.9, -.1), (0, 1, 0), 1.0, 2.2, SHADE, .15)
        rev(K, [(0, -3.0), (.8, -2.8), (1.25, -2.0), (1.3, 1.2), (1.1, 1.8), (1.35, 3.0), (1.22, 3.0), (.8, 1.9), (0, 1.8)], E, [BRONZE, PALE, PEARL, BLUE, SHADE, BRONZE, DARK, ENGINE], 32)
        a = Vector((s * 2.3, -3.4, -1.1))                                          # an arm to hold a hull with
        rod(K, a, a + Vector((s * 1.5, -1.6, -.3)), .26, BRONZE, 12)
        rod(K, a + Vector((s * 1.5, -1.6, -.3)), a + Vector((s * .7, -3.6, -.1)), .2, PALE, 12)
        block(K, frame(a + Vector((s * .7, -3.55, -.1)), (0, -1, 0)), .8, .6, .3, DARK, .05, .1)
        rev(K, [(.16, 0), (.16, .12), (0, .2)], frame((s * 4.98, 1.4, -.2), (s, 0, 0)), GREEN if s < 0 else RED, 10)
    for z in (-2.4,):
        block(K, frame((0, 1.5, z), (0, 0, -1), (0, 1, 0)), 3.0, 1.6, .7, SHADE, .1, .2)
    rev(K, [(.9, 2.3), (.9, 2.75), (.7, 2.9), (0, 2.9)], frame((0, 1.6, 0), (0, 0, 1)), BRONZE, 24)
    NODES[N] = dict(sec=sec, pivot=Vector(), moved=(Vector(), None), clip="Idle")


def pod(sec, n):
    """A work pod for one person, with two arms. It looks along -Y."""
    N = f"WorkPod_{n:02d}"
    K = (sec, N)
    F = frame((0, 0, 0), (0, -1, 0), (0, 0, 1))
    rev(K, [(0, -1.5), (.8, -1.4), (1.3, -.8), (1.45, 0), (1.3, .75), (1.05, 1.1)], F, [SHADE, PALE, PEARL, PEARL, BRONZE], 28)
    rev(K, [(1.05, 1.1), (.9, 1.4), (.5, 1.6), (0, 1.65)], F, GLASS, 28)
    for s in (-1, 1):
        rod(K, (s * 1.3, -.2, -.5), (s * 1.9, -1.4, -.8), .13, BRONZE, 8)
        rod(K, (s * 1.9, -1.4, -.8), (s * .9, -2.7, -.5), .1, PALE, 8)
        rod(K, (s * 1.3, .5, .2), (s * 1.3, 1.9, .2), .3, SHADE, 12)
        rev(K, [(.16, 0), (.16, .1), (0, .14)], frame((s * .7, -1.15, .95), (0, -1, .3)), LAMP, 10)
    NODES[N] = dict(sec=sec, pivot=Vector(), moved=(Vector(), None), clip="Idle")


def watch():
    """Approach control: a round house at the lintel's end, kin of the hall below. It sees both berths, the cargo bay's lanes and everyone who waits outside."""
    sec, c, r = "Lintel_Tip", WATCH, 16.0
    zs = (297, 300.4, 306.6, 311, 318, 325, 331)
    N = 24
    P = lambda a, z: c + Vector((r * cos(rad(a)), r * sin(rad(a)), z)) * 1.0 if True else None      # noqa: E731
    for z0, z1 in zip(zs, zs[1:]):
        for k in range(N):
            a0, a1 = 360 * k / N, 360 * (k + 1) / N
            mid, per = (a0 + a1) / 2, 57.2958 / r
            holes = []
            wide = (a1 - a0) / per
            if z0 == 300.4 and math.cos(rad(mid)) < .8:                             # the watch floor: glass all round, floor to ceiling
                for o in (-1, 1):
                    m, w = mid + o * wide / 4 * per * .94, (wide / 4 - .16) * per
                    for h in (0, 1, 2):
                        holes.append((m - w, m + w, z0 + .25 + 1.92 * h, z0 + .25 + 1.92 * h + 1.82, GLASSES(True)))
            elif z0 == 311 and k % 3 and math.cos(rad(mid)) < .8:                  # the watch's quarters
                for o in (-.8, .8):
                    for z in (313.2, 316.2):
                        holes.append((mid + (o - .5) * per, mid + (o + .5) * per, z - .55, z + .55, GLASSES(random.Random(f"wt{k}{z}").random() < .5)))
            m = BLUE if z0 == 306.6 else PEARL if (k + int(z0)) % 7 else PALE
            plate(sec, P, (a0, a1), (z0, z1), m, c + Vector((0, 0, (z0 + z1) / 2)), holes, trim=(SHADE, .06, .05) if z0 == 300.4 else None, step=2.4, reveal=.16 if z0 == 300.4 else .34)
    up = Matrix.Translation(c)
    rev(sec, [(r - .5, 300.56), (0, 300.56)], up, DARK, 48)                          # the watch floor: low light, so that the eye stays on the sky and on the plot
    rev(sec, [(0, 306.5), (8.6, 306.5), (8.6, 306.42), (9.0, 306.42), (9.0, 306.5), (r - .5, 306.5)], up, [PALE, SHADE, LAMP, SHADE, PALE], 48)
    rev(sec, [(4.6, 300.56), (4.6, 301.4), (4.5, 301.5), (4.5, 306.5)], up, [SHADE, BRONZE, PEARL], 48)
    for j in range(16):
        t = rad(40 + 280 * (j + .5) / 16)
        o, w = Vector((cos(t), sin(t), 0)), Vector((-sin(t), cos(t), 0))
        q = lambda d, z: c + o * d + Vector((0, 0, z))                             # noqa: E731,B023
        block(sec, frame(q(12.7, 300.56), (0, 0, 1), w), 2.9, 1.0, .85, SHADE, .05, .12)
        block(sec, frame(q(12.7, 301.42), Vector((0, 0, 1)) - o * .45, w), 2.8, .95, .1, DARK, .03, .06)
        block(sec, frame(q(12.66, 301.525), Vector((0, 0, 1)) - o * .45, w), 2.4, .6, .03, FIELD if j % 3 else LAMP, .01, .03)
        block(sec, frame(q(11.2, 300.56), (0, 0, 1), w), .55, .55, .5, DARK, .05, .1)
        block(sec, frame(q(11.0, 301.0), (0, 0, 1), w), .55, .14, .75, BLUE, .05, .05)
        if j % 2:
            block(sec, frame(q(4.52, 303.6), o, (0, 0, 1)), 1.7, 2.4, .12, DARK, .03, .08)
            block(sec, frame(q(4.66, 303.6), o, (0, 0, 1)), 1.4, 2.1, .03, FIELD if j % 4 == 1 else LAMP, .01, .05)
    rev(sec, [(r - .2, 331), (r + .5, 331.1), (r + .5, 332.2), (r - .6, 333), (r - 4, 333.6), (r - 4.2, 335.4), (r - 5, 336.2), (r - 10, 336.8), (0, 337)], up, [BRONZE, BRONZE, PEARL, PEARL, BLUE, PALE, PEARL, PEARL], 72)
    rev(sec, [(0, 284.5), (2.2, 284.7), (4.4, 286), (5.0, 288), (5.0, 290.5), (7.5, 291), (12.0, 294), (r - .6, 295.9), (r + .4, 296.3), (r + .4, 297), (r - .2, 297)], up, [SHADE, SHADE, BRONZE, SHADE, BRONZE, PEARL, PEARL, BRONZE, BRONZE, BRONZE], 72)
    M = frame(c + Vector((0, 0, 284.6)), (0, 0, -1), (1, 0, 0))                    # a beam takes hold of a ship that comes in without power
    rev(sec, [(2.4, -.4), (2.4, .4), (2.0, .8), (1.5, .6), (.5, .2), (0, .2)], M, [SHADE, BRONZE, BRONZE, SHADE, FIELD], 40)
    for j in range(4):
        t = T / 4 * (j + .5)
        rod(sec, M @ Vector((2.0 * cos(t), 2.0 * sin(t), .6)), M @ Vector((.7 * cos(t), .7 * sin(t), 1.9)), .13, BRONZE, 10)
    mark("Tractor_02", M @ Vector((0, 0, 2.0)), (-.3, 0, -1), sec)
    for a in (90, 180, 270):                                                       # three flat arrays follow everything that flies
        o = Vector((cos(rad(a)), sin(rad(a)), .28)).normalized()
        q = frame(c + Vector((cos(rad(a)) * 13.6, sin(rad(a)) * 13.6, 340.2)), o, (0, 0, 1))
        block(sec, q @ Matrix.Translation((0, 0, -1.4)), 8.4, 11, 1.4, PALE, .2, .5)
        block(sec, q @ Matrix.Translation((0, 0, -.05)), 7.4, 10, .22, DARK, .05, .3)
        for i in range(-3, 4):
            block(sec, q @ Matrix.Translation((0, i * 1.4, .12)), 6.8, .12, .12, BRONZE, .02, .03)
        for s in (-1, 1):
            girder(sec, c + Vector((cos(rad(a)) * 9, sin(rad(a)) * 9, 336)) + Vector((-sin(rad(a)), cos(rad(a)), 0)) * s * 3.4, q @ Vector((1.5, 0, -1.2)) + Vector((-sin(rad(a)), cos(rad(a)), 0)) * s * 3.4, (-sin(rad(a)), cos(rad(a)), 0), .8, .7, SHADE, .1)
    rod(sec, c + Vector((0, 0, 336.6)), c + Vector((0, 0, 352)), .9, PALE, 24, .5)
    for z, q in ((343, 2.0), (347.5, 1.5)):
        rev(sec, [(.5, z - .3), (q, z - .2), (q, z + .2), (.5, z + .3)], up, BRONZE, 32)
        for j in range(5):
            t = T / 5 * j
            lamp_at = c + Vector((q * cos(t), q * sin(t), z))
            rev((sec, "Approach_Lights"), [(.3, -.25), (.34, 0), (.3, .25)], Matrix.Translation(lamp_at), GO if j % 2 else LAMP, 10)
    lamp(sec, c + Vector((0, 0, 351.8)), (0, 0, 1), WHITE)
    for a in (110, 180, 250):
        o = Vector((cos(rad(a)), sin(rad(a)), 0))
        node_light(sec, c + Vector((0, 0, 328)) + o * (r + .02), o)
    for a in (128, 232):
        o = Vector((cos(rad(a)), sin(rad(a)), 0))
        TURRETS.append((c + Vector((0, 0, 321.5)) + o * (r - .4), o, sec))
    pts = [c + Vector(((r + 1.6) * cos(rad(a)), (r + 1.6) * sin(rad(a)), 297.2)) for a in range(38, 323, 6)]      # a balcony under the glass, for whoever cleans and mends it
    for p, q in zip(pts, pts[1:]):
        o = (p - c - Vector((0, 0, 297.2))).normalized()
        u = (q - c - Vector((0, 0, 297.2))).normalized()
        solid(sec, [[p + o * .5 + Vector((0, 0, z)), p - o * 1.5 + Vector((0, 0, z)), q - u * 1.5 + Vector((0, 0, z)), q + u * .5 + Vector((0, 0, z))] for z in (-.3, 0)], SHADE)
    rail(sec, [p + (p - c - Vector((0, 0, 297.2))).normalized() * .35 for p in pts], [Vector((0, 0, 1))] * len(pts), 1.1, 1.9)


def heel():
    """The post's other side: the station's water, 1,600 people's worth, held where it weighs against the leaf. Armor outside, and the tanks open to the harbor side, where they can be reached."""
    sec, X0, X1, Y0 = "Heel", 106.0, 136.0, 20.0
    FL, ENDS = (32, 88, 150, 206), (62.0, 76.0, 69.0)                              # the long way out is where the weight is needed
    end = lambda z: ENDS[0 if z < FL[1] - 2 else 1 if z < FL[2] + 2 else 2]        # noqa: E731

    def P(u, z, d, Y1=None):                                                       # round the outside: along the far face, over a broad corner, and back along the end
        r, Y1 = 11.0, Y1 or end(z)
        L1, L2 = Y1 - r - Y0, r * T / 4
        if u < L1:
            return Vector((X1 + d, Y0 + u, z))
        if u < L1 + L2:
            a = (u - L1) / r
            return Vector((X1 - r + (r + d) * cos(a), Y1 - r + (r + d) * sin(a), z))
        return Vector((X1 - r - (u - L1 - L2), Y1 + d, z))
    for a, b, Y1 in zip(FL, FL[1:], ENDS):
        n, L = 7, Y1 - 11 - Y0 + 11 * T / 4 + 17
        for j in range(4):
            for k in range(n):
                plate(sec, lambda u, z, Y1=Y1: P(u, z, 0, Y1), (L * k / n, L * (k + 1) / n), (a + (b - a) * j / 4, a + (b - a) * (j + 1) / 4), SHADE, (118, 45, (a + b) / 2), step=4)
        rows_ = (0, .42, 1) if a != 88 else (0, .34, .68, 1)
        runs = []
        for i, (p, q) in enumerate(zip(rows_, rows_[1:])):
            C = (4, 24, 44, L - 1) if i % 2 else (4, 33, L - 1)
            for c0, c1 in zip(C, C[1:]):
                runs.append((c0 + .1, c1 - .1, a + 2.2 + (b - a - 4.4) * p + .2, a + 2.2 + (b - a - 4.4) * q - .2, BLUE if a == 88 and i == 1 else PEARL if (i + int(c0)) % 3 else PALE, sec))
        shells(None, lambda u, z, d, Y1=Y1: P(u, z, d, Y1), runs, (.4, 1.7))
        for y in (36.5, 51.0, 65.3)[:3 if Y1 > 70 else 2]:
            tank(sec, (118.5, y, a + 2.0), (118.5, y, b - 2.0), 6.3, BLUE if a != 88 else TEAL)
            rod(sec, (111.0, y + 4.6, a + 1), (111.0, y + 4.6, b - 1), .5, BRONZE, 12)
        for y in (29.2, 43.8, 58.2, 73.4)[:4 if Y1 > 70 else 3]:
            girder(sec, (109, y, a), (109, y, b), (-1, 0, 0), 1.9, 2.4, PALE, .3)
            girder(sec, (109, y, a + 3), (132, y, a + 3), (0, 0, 1), 1.4, 2.0, SHADE, .2)
        for z in (a + (b - a) / 2,):
            rail(sec, [Vector((110.2, y, z)) for y in (30.5, 42.5)], [Vector((-1, 0, 0))] * 2, 1.0, 2)
            girder(sec, (110.0, 21, z), (110.0, Y1 - 2, z), (-1, 0, 0), 1.6, 1.2, PALE, .2)
    for z, Y1 in zip(FL, (62.0, 76.0, 76.0, 69.0)):
        L = Y1 - 11 - Y0 + 11 * T / 4 + 17
        solid(sec, [[P(u, z + h, 1.2 - e, Y1) for u in [L * i / 30 for i in range(31)]] + [Vector((X0 + e, Y1 + 1.2 - e, z + h)), Vector((X0 + e, Y0, z + h))] for h, e in ((-1.7, .4), (-1.3, 0), (1.3, 0), (1.7, .4))], PEARL)
        pts = [P(L * (i + .2) / 30.2, z, 1.15, Y1) for i in range(31)]
        outs = [(P(L * i / 30, z, 2, Y1) - P(L * i / 30, z, 1, Y1)).normalized() for i in range(31)]
        beam(sec, pts, outs, 1.1, .5, BRONZE, .1, .2)
        rail(sec, [Vector((X0 + .4, y, z + 1.7)) for y in range(27, int(Y1), 6)], [Vector((0, 0, 1))] * len(range(27, int(Y1), 6)), 1.1, 2)
        for y in range(28, int(Y1), 9):
            block((sec, f"{ID[sec]}_WayLight"), frame((X0 + .02, y, z + .3), (-1, 0, 0), (0, 1, 0)), 2.0, .35, .12, LAMP, .02, .06)
    for z in (118, 181):
        Y1, o = end(z), Vector((0, 1, 0))
        TURRETS.append((Vector((120.5, Y1 + 1.0, z)), o, sec))
    for z in (60, 100, 138):
        Y1 = end(z)
        rod(sec, (119, Y1, z), (119, Y1 + 1.9, z), 1.15, SHADE, 24)
        node_light(sec, Vector((119, Y1 + 1.85, z)), (0, 1, 0))
    for z in (34, 204):
        Y1 = end(z)
        lamp(sec, (X1 - 11 + 12 * cos(.78), Y1 - 11 + 12 * sin(.78), z), (1, 1, 0), GREEN)


def port_gate():
    """The cargo bay's mouth on the post's far side, ringed in bronze. Built where its plan was drawn, and moved out by BAY_X."""
    sec, r = CORE, HUB_R
    P = lambda a, x: Vector((x, r * cos(rad(a)), r * sin(rad(a))))                 # noqa: E731
    for k in range(24):
        for x0, x1, m in ((84, 89.5, PEARL), (89.5, HUB1 - 1.2, BLUE)):
            plate(sec, P, (15 * k, 15 * k + 15), (x0, x1), m, ((x0 + x1) / 2, 0, 0), step=2.2)
    M0 = frame((0, 0, 0), (1, 0, 0), (0, 1, 0))
    rev(sec, [(r + 2.4, 90.6), (r + 2.2, 92.2), (r + 1.3, 92.9), (r, 93.1)], M0, [SHADE, PEARL, PEARL], 96)
    rev(sec, [(r - .3, HUB1 - 1.3), (r + .35, HUB1 - 1.2), (r + .4, HUB1 - .2), (r, HUB1 + .25), (r - .8, HUB1 + .3), (r - 1.1, HUB1)], M0, BRONZE, 96)
    out = frame((HUB1, 0, 0), (1, 0, 0), (0, 1, 0))
    up = 1 if (out.to_3x3() @ Vector((0, 1, 0))).z > 0 else -1
    face(sec, out, disc(r - 1.0), ((-21, -14.9, -5, 5, 14.9, 21), sorted(up * z for z in (-21, -11.5, -.1, 8.6, 21))), lambda i, j: BLUE if 1 <= i <= 3 and (j == (3 if up > 0 else 0)) else PEARL, lambda x, y: abs(x) < 14.9 and -11.5 < y * up < -.1)
    bay(out, up)


def dish():
    """The great dish that listens for anyone in trouble."""
    sec = "Post_Lower"
    M = Matrix()
    rev(sec, [(7.1, -1.2), (7.1, 1.0), (6.9, 1.3), (6.5, 1.3), (6.3, 1.1), (5.0, .4), (3.2, -.2), (1.2, -.52), (0, -.55)], M, [SHADE, BRONZE, BRONZE, BRONZE, PALE, PALE, PALE, PALE], 72)
    for a in (30, 150, 270):
        rod(sec, (6.0 * cos(rad(a)), 6.0 * sin(rad(a)), 1.2), (0, 0, 4.5), .1, BRONZE, 10)
    rod(sec, (0, 0, 3.9), (0, 0, 5.0), .45, SHADE, 20, .6)


# ---------------------------------------------------------------- the leaf
# the homes' side, panel by panel: what lies behind each stretch. The rows are counted from below, the columns from the post.
#   Plain armor lies between them, in front of stores, workshops and lift shafts.
#   family, cabins: homes     common: mess halls, schools and courts, two decks high     green: greenhouses     tanks: water, air and machinery, with no windows
BEHIND = {
    "a": ((0, 0, .6, .46, "family"), (.6, 0, 1, .70, "green"), (0, .46, .30, 1, "tanks"), (.30, .46, .6, .70, "common"), (.30, .70, .75, 1, "cabins")),
    "b": ((0, 0, .40, .62, "cabins"), (.40, 0, 1, .30, "tanks"), (.40, .30, .7, .62, "common"), (.7, .30, 1, .8, "family"), (0, .62, .30, 1, "family")),
    "c": ((0, 0, 1, .32, "family"), (0, .32, .5, .78, "green"), (.5, .62, 1, 1, "tanks"), (0, .78, .5, 1, "common")),
    "d": ((0, 0, .3, 1, "tanks"), (.3, 0, .7, .32, "common"), (.3, .32, .7, 1, "family"), (.7, .54, 1, 1, "family")),
    "e": ((0, 0, .5, .32, "common"), (.5, 0, 1, .46, "family"), (0, .54, .5, 1, "family"), (.5, .46, .8, 1, "green"), (.8, .46, 1, 1, "tanks")),
}
PANELS = {(0, 0): "d", (0, 1): "b", (1, 0): "a", (1, 1): "c", (2, 0): "e", (2, 1): "d", (3, 0): "c", (3, 1): "a", (4, 0): "b", (4, 1): "e"}
STANDS = {"family": 1.3, "cabins": 0.0, "common": .7, "green": 2.3, "tanks": -2.2}                    # how far each stands out from the wall
AWAKE = (.86, .22, .64, .40, .74, .12, .55)                                     # the station never sleeps all at once: each neighborhood keeps its own hours
SERVICE = ((.168, .262), (.712, .798))                                          # two lit ways through the armor, where the lifeboats lie


def districts(rows_, columns):
    """Every stretch of the homes' side: first and last column, first and last row, what it is, and a number."""
    out = []
    for tier, (a, b) in enumerate(zip(TIERS, TIERS[1:])):
        D = [d for d, (z0, z1) in enumerate(rows_) if z0 > a + 6.0 and z1 < b - 6.0 or tier == 0 and a + 2 < z0 and z1 < b - 6 or tier == 4 and z0 > a + 6 and z1 < b - 2]
        for side, (k0, k1) in enumerate(((3, 12), (14, 22))):
            n, m = k1 - k0 + 1, len(D)
            for u0, v0, u1, v1, kind in BEHIND[PANELS[(tier, side)]]:
                out.append((k0 + round(u0 * n), k0 + round(u1 * n) - 1, D[0] + round(v0 * m), D[0] + round(v1 * m) - 1, kind, len(out)))
    return out


def the_leaf():
    """The one leaf of the door, grown out of its post: no hinge, and nothing to close against. Armor outside, a town inside."""
    step = 3.6
    rows_ = [(-28.5 + step * k, -28.5 + step * (k + 1)) for k in range(83)]
    wide = MODULE / LEAF_W
    areas = districts(rows_, 24)
    where = {(k, d): a for a in areas for k in range(a[0], a[1] + 1) for d in range(a[2], a[3] + 1)}
    per = 1 / MODULE
    open_ = set()                                                                  # the cells that the leaf's outline leaves whole
    for d, (z0, z1) in enumerate(rows_):
        zc, zm = z0 + 1.7, (z0 + z1) / 2
        end = edge_t(z0 if zm < LEAF_Z else z1)
        n = int((end - T0) / wide)
        gap = min(abs(zm - t) for t in TIERS)
        for k in range(n):
            t0, t1 = T0 + wide * k, T0 + wide * (k + 1)
            last = k == n - 1
            mid = (t0 + t1) / 2
            area = where.get((k, d)) if k < n - 2 else None
            if area and not all((k, e) in open_ or int((edge_t(rows_[e][0] if sum(rows_[e]) / 2 < LEAF_Z else rows_[e][1]) - T0) / wide) - 2 > k for e in range(area[2], area[3] + 1)):
                area = None                                                        # a stretch is whole in its column, or the column is plain armor
            kind = area[4] if area else ""
            out_ = STANDS.get(kind, 0.0)
            P = (lambda u, z, t0=t0: leaf(t0 + (edge_t(z) - t0) * u, z, REC)) if last else (lambda u, z, t0=t0, o=out_: leaf(t0 + wide * u, z, REC - o))
            holes, lit, trim = [], [False, False], None
            sec = leaf_section(mid, zm)
            f, top, show = z0 + .15, z1 - .3, kind
            if area:
                open_.add((k, d))
                j = d - area[2]
                dice = random.Random(f"{area[5]}.{k}.{d}")
                awake = AWAKE[area[5] % len(AWAKE)]
                if kind == "common" and (j % 2 or d < area[3]):                    # two decks high: the lower half of each window wall, then the upper
                    low = j % 2 == 0
                    for o in (-2.85, -.95, .95, 2.85):
                        for h in (.84, 2.18) if low else (.16, 1.50):               # no pane is larger than two people can carry
                            holes.append((.5 + (o - .84) * per, .5 + (o + .84) * per, z0 + h, z0 + h + 1.26, GLASSES(True)))
                    trim, lit = (SHADE, .08, .10), [True, True]
                    if low:
                        top = z1 + step - .3
                    else:
                        show = ""
                elif kind == "green":
                    for o in (-3.0, -1.0, 1.0, 3.0):
                        for h in (.28, 1.84):
                            holes.append((.5 + (o - .92) * per, .5 + (o + .92) * per, z0 + h, z0 + h + 1.46, "open"))
                    trim, show = (PALE, .07, .09), ""
                    decks = area[3] - area[2] + 1
                    garden(sec, mid, wide, z0, z1, REC - out_, "high" if j % 2 else "low" if j + 1 < decks else "one", j // 2 + k)
                elif kind == "family":                                             # a living room with a wide window, and two bedrooms. Every other deck is turned round
                    on = dice.random() < awake
                    lit = [on, on and dice.random() < .7]
                    s = 1 if (j + k) % 2 else -1
                    for o, w, lo, hi in ((-2.5, .72, -1.05, 1.15), (-.95, .72, -1.05, 1.15), (1.6, .36, -.5, .9), (2.95, .36, -.5, .9)):
                        holes.append((.5 + (s * o - w) * per, .5 + (s * o + w) * per, zc + lo, zc + hi, GLASSES(lit[0 if w > .5 else 1])))
                    lit = lit if s > 0 else lit[::-1]
                    trim = (SHADE, .07, .06)
                elif kind != "tanks":
                    kind = show = "pair"
                    lit = [dice.random() < awake for _ in range(2)]
                    for a in home("pair", .5, per):
                        holes.append((a - .34 * per, a + .34 * per, zc - .6, zc + .75, GLASSES(lit[a > .5])))
                else:
                    show = ""
            elif 3.0 < gap < 6.2 and 2 < k < n - 2 and k != 13 and (k // 3 + d // 9) % 3:
                kind = show = "hall"                                               # lit streets run along the bulkhead decks, in stretches
                lit = [True, True]
                for o in (-2.6, -.87, .87, 2.6):
                    holes.append((.5 + (o - .8) * per, .5 + (o + .8) * per, zc - 1.0, zc + 1.1, GLASSES(True)))
                trim = (SHADE, .1, .08)
            tone = DARK if area and area[4] == "tanks" else BLUE if gap < 3.0 else PALE if area and area[4] in ("common", "green") else PEARL if random.Random(f"{d}{k}").random() < .8 else PALE
            plate(sec, P, (0, 1), (z0, z1), tone, leaf(mid, zm, 30), holes, trim=trim, step=2.4, reveal=.2 if kind == "green" else .34, skip=lambda q: in_post(q, -.8))
            if show and show != "tanks":
                LAYOUT.append(dict(at=leaf(mid, zc, REC - out_), out=-leaf_out(mid), kind=show, n=len(holes), lit=lit, sec=sec, f=f, top=top, a=(t0, t1), place=lambda t, z, q, o=out_: leaf(t, z, REC - o + .5 + q)))
    for k0, k1, d0, d1, kind, number in areas:                                     # each stretch has its own edge, and what its people need outside
        K = [k for k in range(k0, k1 + 1) if (k, d0) in open_]
        if K:
            surround(K[0], K[-1], rows_[d0][0], rows_[d1][1], kind, number, wide)
    for za, zb in ((-32, -28.5), (rows_[-1][1], 274)):                            # the ends, past the last deck
        zm = (za + zb) / 2
        for k in range(14):
            a, b = T0 + (edge_t(zm) - T0) * k / 14, T0 + (edge_t(zm) - T0) * (k + 1) / 14
            plate(leaf_section((a + b) / 2, zm), lambda u, z, a=a, b=b: leaf(a + (b - a) * u, z, REC), (0, 1), (za, zb), SHADE, leaf(a, zm, 30), step=2.4, skip=lambda q: in_post(q, -.8))
    # the frame on this side: uprights and rails as strong as those on the back. Between them the homes lie in shelter
    for k in (2, 13, 23.6):
        t = T0 + wide * (k + .5)
        for a, b in zip(TIERS, TIERS[1:]):
            S = [z for z in (max(-31, a) + (min(273, b) - max(-31, a)) * i / 16 for i in range(17)) if t < edge_t(z) - .02]
            if len(S) > 2:
                sec = leaf_section(t, (a + b) / 2)
                beam(sec, [leaf(t, z, REC) for z in S], [-leaf_out(t)] * len(S), 5.6, 4.6, PEARL, .8)
                o, u = -leaf_out(t), (leaf(t + .01, 0) - leaf(t, 0)).normalized()
                for z in range(int(S[0]) + 8, int(S[-1]) - 4, 9):                  # a lit way climbs each upright, with a rail on either side
                    block((sec, f"{ID[sec]}_WayLight"), frame(leaf(t, z, REC - 4.58), o, u), 1.6, .34, .14, LAMP, .02, .06)
                for s in (-1, 1):
                    q = [z for z in S if S[0] + 4 < z < S[-1] - 4]
                    if len(q) > 1:
                        rail(sec, [leaf(t, z, REC - 4.6) + u * s * 1.3 for z in q], [o] * len(q), .9, 2.2)
    for z in TIERS[1:-1]:
        for a, b in ((T0 + .07, .5), (.5, edge_t(z) - .004)):
            S = [a + (b - a) * i / 14 for i in range(15)]
            sec = leaf_section((a + b) / 2, z + .1)
            beam(sec, [leaf(t, z, REC) for t in S], [-leaf_out(t) for t in S], 4.0 if z in RAILS else 1.6, 4.2 if z in RAILS else .9, PEARL, .8 if z in RAILS else .2)
            if z not in RAILS:
                continue
            q = [leaf(t, z, REC - 4.05) for t in S]
            q[0], q[-1] = q[0].lerp(q[1], .02), q[-1].lerp(q[-2], .02)
            beam(sec, q, [-leaf_out(t) for t in S], 1.5, .5, BRONZE, .12, .1)
            for s in (-1, 1):                                                      # people walk on it, above and below
                W = [a + (b - a) * i / 24 for i in range(1, 24)]
                clear = [t for t in W if min(abs(t - (T0 + wide * (k + .5))) for k in (2, 13, 23.6)) > .016]
                for p, q_ in zip(clear, clear[1:]):
                    if q_ - p < .03:
                        rail(sec, [leaf(t, z + 2.0 * s, REC - 3.2) for t in (p, q_)], [Vector((0, 0, s))] * 2, 1.1, 2.0)
                for t in clear[::2]:
                    block((sec, f"{ID[sec]}_WayLight"), frame(leaf(t, z + 1.98 * s, REC - 2.2), (0, 0, s), LEAF_ALONG), 1.6, .3, .1, LAMP, .02, .05)
    leaf_armor()
    rim()
    for t, z in ((.875, 246), (.93, 46), (.33, 262), (.33, -20), (.68, -20), (.93, 192)):
        if t < edge_t(z) - .02:
            TURRETS.append((back(t, z) + leaf_out(t) * 1.5, leaf_out(t), leaf_section(t, z)))
    for t, z in ((.10, 110), (.10, 200), (.90, 92), (.90, 156), (.46, 26.2), (.46, 88.2), (.46, 150.2), (.46, 212.2)):
        o, high = leaf_out(t), 3.22 if t == .46 else 2.1
        rod(leaf_section(t, z), back(t, z) - o * .2, back(t, z) + o * (high + .02), 1.25, SHADE, 24)
        node_light(leaf_section(t, z), back(t, z) + o * high, o)
    for z, t in ((-31, .55), (273, .55)):
        lamp(leaf_section(t, z), back(t, z + (1 if z < 0 else -1)), leaf_out(t), RED)
    for k, (t, z) in enumerate(((.755, 34), (.755, 204), (.55, -28.6), (.54, 270.6))):
        thruster(leaf_section(t, z), k + 1, back(t, z) + leaf_out(t) * .25, leaf_out(t))


def garden(sec, mid, wide, z0, z1, d, level, n):
    """One deck of a greenhouse, one module wide. level: low (trees, which rise past the gallery above), high (the gallery), or one (a deck by itself).
    It has beds, soil, water and lamps. Each plant is an empty node at the height of the soil, Plant_<kind>_<nnn>, for the plants of plants/."""
    A = lambda u, z, q: leaf(mid + wide * (u - .5), z, d + .3 + q)                 # noqa: E731
    add(sec, [A(0, z0 + .1, 4.4), A(1, z0 + .1, 4.4), A(1, z1 - .1, 4.4), A(0, z1 - .1, 4.4)], [[0, 1, 2, 3]], CABIN, [list(tone_uv(0, .1, .9))])      # lit by the lamps that the plants grow toward
    deep = 2.0 if level == "high" else 4.4                                         # the gallery leaves room for the crowns
    add(sec, [A(0, z0 + .12, 0), A(1, z0 + .12, 0), A(1, z0 + .12, deep), A(0, z0 + .12, deep)], [[0, 1, 2, 3]], SHADE)
    deep = 2.0 if level == "low" else 4.4
    add(sec, [A(0, z1 - .12, 0), A(1, z1 - .12, 0), A(1, z1 - .12, deep), A(0, z1 - .12, deep)], [[3, 2, 1, 0]], SHADE)
    up = Vector((0, 0, 1))
    along = (A(1, 0, 0) - A(0, 0, 0)).normalized()
    M = Matrix((along, A(.5, 0, 1) - A(.5, 0, 0), up)).transposed().to_4x4()       # x along the glass, y inward, z up from the floor
    M.translation = A(.5, z0 + .12, 0)
    moved(lambda: beds((sec, ""), z1 - z0 - .25, level), M)
    herbs = ("greens", "herbs")[n % 2]
    spots = [(herbs, x, .85, FRONT - .05) for x in (-2.7, 0, 2.7)]
    spots += [("elm", x, 3.35, BACK - .05) for x in ((-2.1, 2.1) if n % 3 else (0,))] if level == "low" else [("herbs", x, 3.3, BACK - .05) for x in (-2.7, 0, 2.7)] if level == "one" else []
    for kind, x, y, z in spots:
        PLANTED[kind] += 1
        mark(f"Plant_{kind}_{PLANTED[kind]:03d}", M @ Vector((x, y, z)), -leaf_out(mid), sec)


PLANTED = defaultdict(int)
FRONT, BACK = .50, .74                           # how high the beds are. Soil fills them to 5 cm below the rim: a tree's roots get 69 cm


def beds(key, high, level):
    """Beds of soil, pipes that water them, and the lamps that the plants grow toward."""
    at = lambda x, y, z: Matrix.Translation((x, y, z))                             # noqa: E731

    def bed(y, deep, h):
        L = MODULE * .96
        for s in (-1, 1):
            block(key, at(0, y + s * (deep / 2 - .04), 0), L, .08, h, PALE, .012, .02)
            block(key, at(s * (L / 2 - .04), y, 0), .08, deep - .16, h - .004, PALE, .012, .02)
        n = 14
        V = [Vector((x, y_, h - .05 + .012 * sin(x * 5.1 + y_ * 9) * sin(y_ * 7 + x))) for x in ((i / n - .5) * (L - .16) for i in range(n + 1)) for y_ in (y - deep / 2 + .08, y, y + deep / 2 - .08)]
        add(key, V, [[i * 3 + j, (i + 1) * 3 + j, (i + 1) * 3 + j + 1, i * 3 + j + 1] for i in range(n) for j in (0, 1)], SOIL)
        for s in (-1, 1):                                                          # two hoses lie on the soil, and a riser feeds them
            rod(key, (-L / 2 + .62, y + s * deep * .2, h - .030), (L / 2 - .62, y + s * deep * .2, h - .030), .012, GUN, 6)
        rod(key, (L / 2 - .66, y - deep * .2, h - .030), (L / 2 - .66, y + deep * .2, h - .030), .014, GUN, 6)
    bed(.85, .90, FRONT)
    block(key, at(0, .85, high - .16), MODULE * .84, .16, .06, GUN, .01, .03)      # lamps over the front bed
    block(key, at(0, .85, high - .175), MODULE * .82, .10, .02, WORK, .004, .02)
    if level == "high":                                                            # a gallery's rail, and lamps over the crowns
        for x in (-.5, -.25, 0, .25, .5):
            rod(key, (x * MODULE * .98, 1.95, 0), (x * MODULE * .98, 1.95, 1.05), .022, GUN, 8)
        for z in (.4, .75, 1.08):
            rod(key, (-MODULE / 2, 1.95, z), (MODULE / 2, 1.95, z), .018 if z < 1 else .026, GUN, 8)
        for y in (2.7, 3.7):
            block(key, at(0, y, high - .24), MODULE * .90, .30, .12, GUN, .02, .05)
            block(key, at(0, y, high - .255), MODULE * .87, .22, .02, WORK, .004, .04)
    else:
        bed(3.35, 1.60, BACK)
        rod(key, (MODULE * .39, 4.184, 0), (MODULE * .39, 4.184, high), .025, GUN, 10)                            # the main that waters both beds
        rod(key, (MODULE * .39, 4.16, BACK + .10), (MODULE * .39, 3.6, BACK + .10), .025, GUN, 8)
    if level == "one":
        for y in (2.9, 3.8):
            block(key, at(0, y, high - .24), MODULE * .90, .30, .12, GUN, .02, .05)
            block(key, at(0, y, high - .255), MODULE * .87, .22, .02, WORK, .004, .04)


def along_leaf(t, d, f):
    """The place d meters along the leaf from t. f: leaf or back."""
    return t + d * .002 / (f(t + .001, LEAF_Z) - f(t - .001, LEAF_Z)).length


def surround(k0, k1, z0, z1, kind, number, wide):
    """The edge of one stretch of the homes' side, and what stands in front of it."""
    t0, t1 = T0 + wide * k0, T0 + wide * (k1 + 1)
    d = REC - STANDS[kind]
    i = .36 / LEAF_W
    own = list(STANDS).index(kind)
    sink = 2.8 + STANDS[kind] + .06 * own                     # where two borders meet, one reaches deeper than the other
    n = 2 * (k1 - k0 + 1)
    T_ = [t0 + i + (t1 - t0 - 2 * i) * j / n for j in range(n + 1)]
    tone = SHADE if kind == "tanks" else PALE
    for z in (z0 + .36, z1 - .36):
        for cut in TIERS:
            assert not z0 < cut < z1
        half = [[t for t in T_ if t <= .5 + .02], [t for t in T_ if t >= .5 - .02]] if t0 < .5 - .03 and t1 > .5 + .03 else [T_]
        for H_ in half:
            if len(H_) > 1:
                beam(leaf_section(sum(H_) / len(H_), z), [leaf(t, z, d) for t in H_], [-leaf_out(t) for t in H_], .72, .42, tone, .1, sink)
    for t in (along_leaf(t0, .23, leaf), along_leaf(t1, -.23, leaf)):
        beam(leaf_section(t, (z0 + z1) / 2), [leaf(t, z, d) for z in (z0 + .2 + .03 * own, (z0 + z1) / 2, z1 - .2 - .03 * own)], [-leaf_out(t)] * 3, .72, .46, tone, .1, sink)
    dice = random.Random(number)
    if kind == "tanks":                                                            # water, air and heat: no windows, and everything within reach of a spacewalk
        z, flip = z0 + 1.6, number % 2
        while z + 4.4 < z1:
            r = (1.55, 1.95)[flip % 2]
            if flip % 3 == 2:                                                      # louvers that give off heat
                for j in range(5):
                    zz = z + .2 + j * .78
                    a, b = t0 + .016, t1 - .016
                    S = [a + (b - a) * q / n for q in range(n + 1)]
                    beam(leaf_section((a + b) / 2, zz), [leaf(t, zz, d) for t in S], [(-leaf_out(t) + Vector((0, 0, .55))).normalized() for t in S], .16, 1.25, HEAT if j % 2 else SHADE, .03, .3)
                z += 4.4
            else:
                m = max(1, round((t1 - t0) * LEAF_W / 21))
                for q in range(m):
                    a, b = t0 + .010 + (t1 - t0 - .020) * q / m, t0 + .010 + (t1 - t0 - .020) * (q + 1) / m - .004
                    long = (leaf(b, z) - leaf(a, z)).length                        # tanks come in whole meters
                    a, b = a + (b - a) * (long % 1) / long / 2, b - (b - a) * (long % 1) / long / 2
                    c = (a + b) / 2
                    tank(leaf_section(c, z), leaf(a, z + r, d - r * .75), leaf(b, z + r, d - r * .75), r, (BLUE, WARM, PALE)[(q + flip) % 3])
                z += 2 * r + .5
            flip += 1
        for t in (t0 + .012, t1 - .012):                                           # mains that feed them
            rod(leaf_section(t, z0 + 5), leaf(t, z0 + 1, d - .9), leaf(t, z1 - 1, d - .9), .32, BRONZE, 10)
    elif kind in ("green", "common"):                                              # a narrow walk under the glass, for whoever cleans and mends it
        for a, b in zip(T_, T_[1:]):
            if leaf_section(a, z0 + 1) == leaf_section(b, z0 + 1):
                rail(leaf_section(a, z0 + 1), [leaf(t, z0 + .74, d - .34) for t in (a, b)], [-leaf_out(t) for t in (a, b)], .55, 2.1)
        for t in T_[1:-1:4]:
            sec = leaf_section(t, z1 - 1)
            block((sec, f"{ID[sec]}_WayLight"), frame(leaf(t, z1 - .36, d - .41), -leaf_out(t), LEAF_ALONG), 1.0, .22, .1, LAMP, .02, .04)


def leaf_armor():
    """The leaf's back: a dark structure, thick plates in courses over it, and two lit ways between them where the lifeboats lie and repairs begin."""
    Z = [-32, -25]
    for a, b in zip(TIERS, TIERS[1:]):
        Z += [a + 7 + (b - a - 14) * i / 5 for i in range(6)]
    Z = sorted({*Z, 267, 274})
    cols = [T0, .08, *SERVICE[0], .34, .42, .5, .57, .64, *SERVICE[1], .89]
    for z0, z1 in zip(Z, Z[1:]):
        zm = (z0 + z1) / 2
        end = min(edge_t(z0), edge_t(z1))
        C = [c for c in cols if c < end - .05] + [None]
        for a, b in zip(C, C[1:]):
            m = (a + (b or end)) / 2
            P = lambda u, z, a=a, b=b: back(a + ((b or edge_t(z)) - a) * u, z)     # noqa: E731
            way = any(p <= a < q for p, q in SERVICE)
            plate(leaf_section(m, zm), P, (0, 1), (z0, z1), SHADE if way else DARK, leaf(m, zm, -30), step=4.0, gap=.08 if way else 0, edge=.12 if way else .02, flange=way, slack=.01 if way else .05, skip=lambda q: in_post(q, -.8))
    P = lambda t, z, d: back(t, z) + leaf_out(t) * d                               # noqa: E731
    R_ = random.Random(12)
    runs, bare = [], None
    courses = ((.30, .68), (.24, .52, .78), (.38, .70), (.22, .60), (.34, .66))
    for tier, (a, b) in enumerate(zip(TIERS, TIERS[1:])):
        lo, hi = a + (2.0 if a < -30 else 3.0), b - (2.0 if b > 270 else 3.0)
        cuts = [0, *courses[tier], 1]
        for r, (p, q) in enumerate(zip(cuts, cuts[1:])):
            z0, z1 = lo + (hi - lo) * p + .22, lo + (hi - lo) * q - .22
            end = min(edge_t(z) for z in (z0, (z0 + z1) / 2, z1)) - .014
            m = R_.uniform(.41, .47), R_.uniform(.54, .60)
            spans = [(.03, SERVICE[0][0]), *(((SERVICE[0][1], m[0]), (m[0], m[1]), (m[1], SERVICE[1][0])) if (tier + r) % 3 else ((SERVICE[0][1], .49), (.49, SERVICE[1][0]))), (SERVICE[1][1], end)]
            for i, (t0, t1) in enumerate(spans):
                t1 = min(t1, end)
                if t1 - t0 < .03:
                    continue
                edge = i == len(spans) - 1
                x = R_.random()
                tone = BLUE if edge and 0 < tier < 4 else PALE if x < .2 else PEARL
                spot = (tier, r, i)
                if spot == (2, 1, 2):
                    bare = (t0, t1, z0, z1)                                        # one plate is off: it is being replaced
                    continue
                if spot in ((1, 0, 1), (3, 1, 3), (4, 0, 1)):
                    tone = WARM if spot[0] == 3 else SHADE                         # new plates, still in their primer
                if edge and t1 - t0 > .11:
                    runs.append((t0 + .001, (t0 + t1) / 2, z0, z1, PEARL, leaf_section(t0, (z0 + z1) / 2)))
                    t0 = (t0 + t1) / 2
                runs.append((t0 + .001, t1 - .001, z0, z1, tone, leaf_section((t0 + t1) / 2, (z0 + z1) / 2) if not t0 < .5 < t1 else leaf_section(.49 if t0 + t1 < 1 else .51, (z0 + z1) / 2)))
    shells(None, P, runs)
    for z in TIERS[1:-1]:                                                          # the bulkheads show as strong rails
        for a, b in ((T0 + .01, .4998), (.5002, edge_t(z) - .008)):
            S = [a + (b - a) * i / 12 for i in range(13)]
            w, h = (4.6, 2.8) if z in RAILS else (3.0, 2.5)
            sec = leaf_section((a + b) / 2, z + .1)
            pts, outs = [back(t, z) for t in S], [leaf_out(t) for t in S]
            beam(sec, pts, outs, w, h, PALE, .35, .4)
            q = [p + o * (h - .15) for p, o in zip(pts, outs)]
            q[0], q[-1] = q[0].lerp(q[1], .01), q[-1].lerp(q[-2], .01)
            beam(sec, q, outs, w * .24, .45, BRONZE, .08, .1)
    boat = 0
    for n, (w0, w1) in enumerate(SERVICE):
        c = (w0 + w1) / 2
        for a, b in zip(TIERS, TIERS[1:]):
            lo, hi = a + 2.6, b - 2.6
            if c > edge_t(lo if a < 0 else hi) - .02:
                lo, hi = max(lo, next((z for z in range(-32, 120) if edge_t(z) - .02 > w1), lo)), min(hi, next((z for z in range(274, 120, -1) if edge_t(z) - .02 > w1), hi))
            sec = leaf_section(c, (a + b) / 2)
            zs = [lo + (hi - lo) * i / 10 for i in range(11)]
            o, u = leaf_out(c), (back(c + .01, 50) - back(c, 50)).normalized()
            for t in (along_leaf(w0, .55, back), along_leaf(w1, -.55, back)):                                       # strong curbs on both sides of the way
                beam(sec, [back(t, z) for z in zs], [o] * 11, 1.5, 2.3, PALE, .25, .4)
                s = 1 if t < c else -1
                for z in [lo + 3 + 6.5 * i for i in range(int((hi - lo - 5) / 6.5) + 1)]:
                    block((sec, f"{ID[sec]}_WayLight"), frame(back(t, z) + u * s * .77 + o * 1.1, u * s, (0, 0, 1)), 1.7, .3, .12, LAMP, .02, .05)
            for t, r, m in ((c - .0035, .34, BRONZE), (c + .0005, .22, PALE), (c + .0038, .42, WARM)):      # power, air and water
                run = [back(t, lo + .5 + (hi - lo - 1) * i / 6) + o * (r + .12) for i in range(7)]
                beam_round(sec, run, r, m)
            for z in zs[1:-1:2]:
                block(sec, frame(back(c, z) - o * .05, o, u), 3.0, .5, .34, SHADE, .05, .08)
            for t in (w0 + .0135, w1 - .0135):
                rail(sec, [back(t, z) for z in zs], [o] * 11, .9, 2.5)
            for z in [lo + 4.5 + 9 * i for i in range(int((hi - lo - 6) / 9) + 1)]:
                for t in (c - .022, c + .022):
                    if boat < 80:
                        boat += 1
                        hatch(sec, boat, back(t, z), o)
    assert boat == 80, boat                                                        # the post's boats are numbered on from there
    repair(*bare)


def repair(t0, t1, z0, z1):
    """The plate that is off: frames, pipes and foam where it was, the new plate half in its place, and two work pods at it."""
    c, zm = (t0 + t1) / 2, (z0 + z1) / 2
    sec, o = leaf_section(c, zm), leaf_out(c)
    u = (back(c + .01, zm) - back(c, zm)).normalized()
    for i in range(7):
        t = t0 + .008 + (t1 - t0 - .016) * i / 6
        beam(sec, [back(t, z0 + .6), back(t, zm), back(t, z1 - .6)], [leaf_out(t)] * 3, .5, .7, BRONZE if i in (0, 6) else SHADE, .06, .1)
    for i in range(4):
        z = z0 + 2 + (z1 - z0 - 4) * i / 3
        S = [t0 + .006 + (t1 - t0 - .012) * j / 8 for j in range(9)]
        beam(sec, [back(t, z) for t in S], [leaf_out(t) for t in S], .7, .95, SHADE, .06, .1)
    for i, (r, m) in enumerate(((.4, WARM), (.25, BRONZE), (.3, PALE))):
        rod(sec, back(t0 + .01, zm - 3 + i * 1.3) + o * (1.3 + r), back(t1 - .01, zm - 3 + i * 1.3) + leaf_out(t1) * (1.3 + r), r, m, 10)
    t2 = t0 + (t1 - t0) * .45
    shells(None, lambda t, z, d: back(t, z) + leaf_out(t) * (d + 2.6), [(t0 + .002, t2, z0 + .4, z1 - .4, WARM, sec)], (.3, 1.5))
    M = frame(back(t2 + .018, zm) + o * 5.5, (0, 0, 1), u)
    moved(lambda: pod(sec, 1), M @ Matrix.Translation((0, 0, 3.5)) @ Matrix.Rotation(rad(-62), 4, "Z"))
    moved(lambda: pod(sec, 2), M @ Matrix.Translation((2.5, 0, -4.5)) @ Matrix.Rotation(rad(-95), 4, "Z"))
    for z in (z0 + 1.5, z1 - 1.5):
        block((sec, f"{ID[sec]}_Floodlight"), frame(back(t1 - .012, z) + o * 1.2, (o - u).normalized(), (0, 0, 1)), 1.6, .8, .3, LAMP, .05, .1)


def rim():
    """The leaf's edge, where its two faces meet: the thickest plate on the station, because it can be hit from either side."""
    spot = [(T0 + (.62 - T0) * i / 40, -LEAF_H) for i in range(40)]
    spot += [(edge_t(LEAF_Z + LEAF_H * sin(a)), LEAF_H * sin(a)) for a in (T / 2 * (i / 120 - .5) for i in range(121))]
    spot += [(T0 + (.62 - T0) * (1 - i / 40), LEAF_H) for i in range(1, 41)]
    spot = [(t, z + LEAF_Z) for t, z in spot]
    L = [0]
    for a, b in zip(spot, spot[1:]):
        L.append(L[-1] + (leaf(*b) - leaf(*a)).length)

    def along(d):
        d = min(max(d, 0), L[-1])
        i = next(i for i in range(len(L) - 1) if d <= L[i + 1] + 1e-6)
        q = (d - L[i]) / max(1e-9, L[i + 1] - L[i])
        return [x + (y - x) * q for x, y in zip(spot[i], spot[i + 1])]
    PROF = [(REC + .2, -1.1), (-1.5, -1.1), (-.75, -1.1), (-.55, .25), (-.1, 1.2), (.8, 2.0), (2.2, 2.4), (4.4, 2.4), (5.8, 2.0), (6.7, 1.2), (7.2, .25), (7.4, -1.1), (8.0, -1.1)]
    MAT = [SHADE, SHADE, SHADE, SHADE, PALE, PALE, BLUE, PALE, PALE, BRONZE, SHADE, DARK]

    def loop(d):
        t, z = along(d)
        a, b = along(d + .6), along(d - .6)
        p, n = leaf(t, z), leaf_out(t)
        g = (leaf(*a) - leaf(*b)).normalized()
        o = g.cross(n).normalized()
        if o.dot(p - leaf(.35, LEAF_Z)) < 0:
            o = -o
        return [p + n * r + o * x for r, x in PROF], n, o, p
    total, steps = L[-1], 220
    k = len(PROF)
    for i in range(steps):
        d0, d1 = total * i / steps, total * (i + 1) / steps
        t, z = along((d0 + d1) / 2)
        A, B = loop(d0), loop(d1)
        V = A[0] + B[0]
        F = [[j, j + 1, k + j + 1, k + j] for j in range(k - 1)]
        if (V[k + 6] - V[6]).cross(V[7] - V[6]).dot(A[2]) > 0:
            F = [f[::-1] for f in F]
        old = random.Random(i).random() < .45
        add(leaf_section(t, z), V, F, [PALE_W if m == PALE else m for m in MAT] if old else MAT)
    m = round(total / 22)
    for i in range(m):                                                             # approach lights, hooded, so that a pilot sees the edge and the homes don't
        d = total * (i + .5) / m
        t, z = along(d)
        pts, n, o, p = loop(d)
        sec = leaf_section(t, z)
        q = (pts[3] + pts[4]) / 2
        M = frame(q, (o * 1.0 - n * .8).normalized(), o.cross(n))
        block(sec, M, 4.2, 1.0, .25, DARK, .06, .15)
        block((sec, f"{ID[sec]}_ApproachLight"), M @ Matrix.Translation((0, 0, .05)), 3.3, .34, .26, LAMP, .03, .1)


TURRETS = []


def sensors():
    """What stands above the corner: eyes and ears, as far from the reactor as the station allows."""
    up = Matrix()
    sec = "Sensors"
    rev(sec, [(3.4, 40.4), (3.8, 40.6), (3.8, 41.3), (3.2, 41.6), (2.6, 46), (2.2, 56), (2.6, 56.4), (2.6, 57.2), (1.9, 57.6), (1.5, 66), (1.9, 66.4), (1.9, 67.0), (.5, 67.6), (.28, 74), (0, 74.2)], up,
        [BRONZE, BRONZE, SHADE, PEARL, PEARL, BRONZE, BRONZE, SHADE, PALE, BRONZE, BRONZE, SHADE, BRONZE, BRONZE], 40)
    K = (sec, "SensorRing")                                                        # turns once a minute: traffic for a light-second round
    rev(K, [(8.0, 49.2), (8.7, 49.4), (8.9, 50.2), (8.7, 51.0), (8.0, 51.2), (7.8, 50.2), (8.0, 49.2)], up, [SHADE, PEARL, PEARL, SHADE, DARK, DARK], 72)
    for k in range(6):
        a = T * k / 6
        rod(K, (2.9 * cos(a), 2.9 * sin(a), 50.2), (8.1 * cos(a), 8.1 * sin(a), 50.2), .22, BRONZE, 12)
        block(K, frame((8.75 * cos(a + T / 12), 8.75 * sin(a + T / 12), 50.2), (cos(a + T / 12), sin(a + T / 12), 0), (0, 0, 1)), .9, 3.0, .3, DARK, .06, .1)
    rev(K, [(2.45, 49.3), (3.1, 49.4), (3.1, 51.0), (2.3, 51.1)], up, BRONZE, 40)
    NODES["SensorRing"] = dict(sec=sec, pivot=Vector((0, 0, 50.2)), moved=(Vector((0, 0, 50.2)), Quaternion((0, 0, 1), rad(60))), clip="Idle")
    for a, z, q in ((40, 61.5, 2.2), (160, 61.5, 2.2), (280, 61.5, 2.2)):          # three dishes talk to ships far out
        d = Vector((cos(rad(a)), sin(rad(a)), .35)).normalized()
        c = Vector((1.7 * cos(rad(a)), 1.7 * sin(rad(a)), z))
        rod(sec, c, c + d * 1.5, .25, SHADE, 12)
        M = frame(c + d * 1.9, d)
        rev(sec, [(0, -.45), (.5, -.42), (q, .55), (q, .7), (q - .12, .68), (.9, -.05), (0, -.2)], M, [SHADE, PEARL, BRONZE, BRONZE, PALE, PALE], 40)
        rod(sec, M @ Vector((0, 0, -.1)), M @ Vector((0, 0, 1.5)), .06, BRONZE, 8)
    for k in range(4):
        a = rad(45 + 90 * k)
        d = Vector((cos(a), sin(a), 0))
        node_light(sec, d * 2.35 + Vector((0, 0, 54)), d)
    lamp(sec, (0, 0, 74.0), (0, 0, 1), WHITE)


def reactor():
    """What hangs under the post, and can be let go."""
    dn = frame((0, 0, 0), (0, 0, -1), (0, 1, 0))
    a, b = "Reactor_Mast", "Reactor_Head"
    rev("Reactor_Mast", [(9.6, 31.6), (9.7, 32.4), (8.2, 33.2), (6.0, 34.8), (4.8, 37.2), (4.4, 40.0)], dn, [BRONZE, PEARL, PEARL, PEARL, PEARL], 64)
    rev(a, [(4.4, 39.8), (4.8, 40.0), (4.8, 40.8), (4.3, 41.0)], dn, BRONZE, 48)
    for k in range(6):                                                             # a long open frame keeps the reactor away from the homes
        t = T * k / 6
        p = lambda z, r, t=t: Vector((r * cos(t), r * sin(t), -z))                 # noqa: E731
        rod(a, p(40.6, 3.9), p(53.4, 3.9), .38, PEARL, 14)
        for z in (40.9, 47.1):
            rod(a, p(z, 3.9), Vector((3.9 * cos(t + T / 6), 3.9 * sin(t + T / 6), -z - 6.1)), .16, BRONZE, 10)
    rod(a, (0, 0, -40.6), (0, 0, -53.4), 1.7, SHADE, 32)
    for z in (47.0, 53.2):
        rev(a, [(3.3, z - .3), (4.4, z - .3), (4.5, z), (4.4, z + .3), (3.3, z + .3)], dn, PALE, 48)
    rev(b, [(0, 53.5), (5.6, 53.5), (6.0, 53.9), (6.0, 55.0), (5.4, 55.4)], dn, [SHADE, BRONZE, PEARL, SHADE], 48)
    z = 55.4                                                                       # the heat goes out between pale fins
    rod(b, (0, 0, -55.2), (0, 0, -71.8), 4.6, HEAT, 48)
    for k in range(17):
        q = 9.2 if 1 < k < 15 else 8.6
        rev(b, [(4.5, z + .55 + k * .92), (q - .2, z + .65 + k * .92), (q, z + .74 + k * .92), (q - .2, z + .83 + k * .92), (4.5, z + .93 + k * .92)], dn, PALE, 72)
    for k in range(6):
        t = T * (k + .5) / 6
        rod(b, (8.2 * cos(t), 8.2 * sin(t), -55.3), (8.2 * cos(t), 8.2 * sin(t), -72.2), .34, BRONZE, 12)
    rev(b, [(5.2, 71.6), (6.6, 71.9), (6.8, 72.6), (6.8, 73.8), (6.3, 74.4)], dn, [SHADE, PEARL, PEARL, BRONZE], 64)
    for k in range(5):                                                             # five cells of sapphire light, held in bronze
        h = 74.6 + k * 2.1
        q = 5.6 - .55 * k
        rev((b, f"ReactorCell_{k + 1:02d}"), [(q - 1.4, h), (q - .5, h + .3), (q - .3, h + .85), (q - .5, h + 1.4), (q - 1.4, h + 1.7)], dn, FIELD, 48)
        rev(b, [(q - 1.6, h + 1.35), (q, h + 1.5), (q + .15, h + 1.8), (q - .1, h + 2.1), (q - 1.6, h + 2.25)], dn, BRONZE, 48)
        NODES[f"ReactorCell_{k + 1:02d}"] = dict(sec=b, pivot=Vector((0, 0, -h - .85)), moved=(Vector((0, 0, -h - .85)), None), clip="Idle")
    rev(b, [(0, 84.0), (1.9, 84.3), (3.1, 85.0), (3.3, 86.0), (2.4, 87.2), (.9, 87.8), (0, 87.9)], dn, [SHADE, PEARL, PEARL, PEARL, BRONZE, SHADE], 48)
    for k in range(4):
        t = rad(45 + 90 * k)
        d = Vector((cos(t), sin(t), 0))
        node_light(b, d * 6.75 + Vector((0, 0, -73.2)), d)
    lamp(b, (0, 0, -87.8), (0, 0, -1), WHITE)


def heart_fittings():
    airlock(CORE, 1, lambda side, z: on_hall(135 - math.degrees(side / rho(9.3)), 8.2 + z), on_hall(135, 0, 32.4) + Vector((0, 0, 8.2)), on_hall(135, 0, 1), 5.9, 1.85, (0, 0))
    for a in (30, 150, -150, -30):                                                 # shield emitters
        for z in (-15.0, 15.4):
            p = on_hall(a, z)
            node_light(homes(a, z), p, hall_out(p))
    for z in (10.9 + 2.4, -6.4):                                                   # handholds: round the hall above and below the promenade, and up and down between them
        pts = [on_hall(360 * i / 96, z) for i in range(97)]
        for a, b in zip(pts, pts[1:]):
            if not any(near_road(q, 6.9) or in_sill(q, .8) for q in (a, b)):
                rail(CORE, [a, b], [hall_out(a), hall_out(b)], .18, 1.3)
    pts = [on_hall(130.5, z) for z in (8.4, 9.7, 11.2, 13.3)]
    rail(CORE, pts, [hall_out(p) for p in pts], .18, 1.0)
    for w, name in ((WAYS["fore"], CORE), (WAYS["aft"], "Berth_Aft")):
        for z, a in ((TUBE_Z, 45), (TUBE_Z, 135), (-TUBE_Z, 225), (-TUBE_Z, 315)):
            road = Road(w, z)
            o = (road.at(0, a, 1) - road.at(0, a, 0)).normalized()
            rail(name, [road.at(37.4, a, TUBE_R + .03), road.at(TRUNK - 2.7, a, TUBE_R + .03)], [o, o], .3, 1.6)
    for i, a in enumerate((-22, 22, 171, -171)):                                   # four boats for the hall
        p = on_hall(a, -20.8)
        hatch(homes(a, -20.8), 111 + i, p, hall_out(p))


def build():
    heart()
    berth(1, "fore")
    berth(2, "aft")
    threshold()
    gate()
    the_leaf()
    heart_fittings()
    for i, (p, n, sec) in enumerate(TURRETS):
        emitter(sec, i + 1, p, n, Vector((.3, -.5, .8)), 2.6)
        rev(sec, [(5.9, -2.6), (5.3, .5), (4.6, .8), (4.3, .2)], frame(p, n), [PALE, SHADE, DARK], 48)
    if INSIDE:
        inner_core()
    weather()


def cone(axis, half, n):
    M = frame((0, 0, 0), axis).to_3x3()
    out = []
    for i in range(n):
        z = 1 - (1 - cos(rad(half))) * (i + .5) / n
        r = math.sqrt(1 - z * z)
        out.append(M @ Vector((r * cos(i * 2.399963), r * sin(i * 2.399963), z)))
    return out


def mesh_of(name, part, mats, origin=Vector(), sharp=32):
    """A mesh with a picture place for every corner: the one that was given, or else meters, seen along the axis that the face looks most."""
    v, f, m, given = part
    me = bpy.data.meshes.new(name)
    P = np.array(v, float)
    me.from_pydata((P - np.array(origin)).tolist(), [], f)
    used = sorted(set(m))
    for i in used:
        me.materials.append(mats[i])
    m = np.array(m)
    me.polygons.foreach_set("material_index", np.searchsorted(used, m).astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    me.update()
    if set(used) - {i for i, (pic, *_) in enumerate(MATS.values()) if pic is None}:
        size = np.array([len(q) for q in f])
        face_ = np.repeat(np.arange(len(f)), size)
        N = np.zeros(len(f) * 3)
        me.polygons.foreach_get("normal", N)
        ax = np.abs(N.reshape(-1, 3)).argmax(1)[face_]
        p = P[np.array([i for q in f for i in q])]
        uv = np.stack([np.where(ax == 0, p[:, 1], p[:, 0]), np.where(ax == 2, p[:, 1], p[:, 2])], 1) / np.array([TILE.get(i, 1.0) for i in range(len(MATS))])[m][face_][:, None]
        uv[np.isin(m, [i for i, (pic, *_) in enumerate(MATS.values()) if pic is None])[face_]] = 0
        have = np.array([q is not None for q in given])
        if have.any():
            uv[have[face_]] = np.array([c for q in given if q is not None for c in q], float)
        if not have.any():
            uv -= np.floor(uv.min(0))
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())
    me.set_sharp_from_angle(angle=rad(sharp))
    me.update()
    return me


def objects(mats):
    """Blender objects: an empty for each section, its hull, its moving parts and its inside."""
    root = bpy.data.objects.new("OpenDoor", None)
    bpy.context.collection.objects.link(root)
    sec_ob, made = {}, {}
    for s in dict.fromkeys(s for s, _ in GEO):
        e = bpy.data.objects.new(ID[s], None)
        e.empty_display_size, e.parent = .1, root
        bpy.context.collection.objects.link(e)
        sec_ob[s] = e

    def place(name, mesh, sec, node):
        """node: what it belongs to, if it moves. Places are measured from the parent's own."""
        up = NODES[node].get("parent") if node in NODES else None
        ob = bpy.data.objects.new(name, mesh)
        ob.parent = made[(sec, up)] if up else sec_ob[sec]
        ob.location = (NODES[node]["pivot"] if node in NODES else Vector()) - (NODES[up]["pivot"] if up else Vector())
        bpy.context.collection.objects.link(ob)
        return ob
    far = lambda n: 0 if n not in NODES or not NODES[n].get("parent") else 1 + far(NODES[n]["parent"])              # noqa: E731
    for (sec, node) in sorted(GEO, key=lambda k: (k[1].startswith("Near_"), far(k[1]))):
        near_ = node.startswith("Near_")
        own = node[5:] if near_ else node
        name = f"{ID[sec]}_{node or 'Hull'}" if node in ("", "Inside", "Bay_Inside") else "Near_" + (own or ID[sec])
        name = name if near_ or node in ("", "Inside", "Bay_Inside") else node
        me = mesh_of(name, GEO[(sec, node)], mats, NODES[own]["pivot"] if own in NODES else Vector(), 55 if near_ else 32)
        if near_ and own in NODES:
            ob = bpy.data.objects.new(name, me)
            ob.parent = made[(sec, own)]
            bpy.context.collection.objects.link(ob)
        else:
            ob = place(name, me, sec, node)
        if near_:
            ob["visible_within_m"] = NEAR_M
        made[(sec, node)] = ob
    shape = {}
    for sec, node, kind, M in USES:                                                # the same mesh, used again and again
        if kind not in shape:
            shape[kind] = mesh_of(kind, SHAPES[kind], mats)
        ob = bpy.data.objects.new(node, shape[kind])
        ob.parent, ob.matrix_basis = sec_ob[sec], M
        bpy.context.collection.objects.link(ob)
        made[(sec, node)] = ob
    for name, at, d, sec in MARKS:
        ride = None
        if isinstance(sec, tuple):                                                 # a collar's marker moves with its gangway
            ride, k, sec = made[sec], sec[1], sec[0]
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = .3
        e.location, e.parent = at - NODES[k]["pivot"] if ride else at, ride or sec_ob[sec]
        e.rotation_euler = d.to_track_quat("-Y", "Z").to_euler()
        bpy.context.collection.objects.link(e)
    for name, at, sec, watts, w, l, ride in LAMPS:
        d = bpy.data.lights.new(name, "SPOT")
        d.energy, d.color, d.spot_size, d.spot_blend, d.shadow_soft_size = watts, (1, .93, .84), rad(165), .6, w / 2
        d.use_custom_distance, d.cutoff_distance = True, 16
        e = bpy.data.objects.new(name, d)
        e.parent, e.location = made[(sec, ride)] if ride else sec_ob[sec], at - (NODES[ride]["pivot"] if ride else Vector())
        e["shape"], e["width_m"], e["length_m"], e["length_axis"] = "panel", w, l, "X"
        bpy.context.collection.objects.link(e)
    return root, sec_ob, made


# ---------------------------------------------------------------- what can't be flown or walked through
CELL = {"Leaf": 32, "Post": 24, "Heel": 24, "Threshold": 12, "Corner": 24, "Lintel": 16, "Reactor": 24, "Sensors": 24, "Pier": 12}    # how large one piece may be. Everything else: 12 m
BAY = ((121.5, 149.2), (-15.5, 15.5), (-10.6, 1.4))                                # the cargo bay, and its mouth
MOUTH = ((149.2, 152.5), (-14, 14), (-10.6, -1.0))
CRATES = []                                                                        # what stands in the bay: middle, half its size


def walks():
    """The ways that people walk outside the hall, as boxes, from the plan."""
    floor = {d["id"]: d["floor"] for d in PLAN["decks"]}
    out = [BAY, MOUTH]
    for c in PLAN["connectors"] + PLAN["rooms"]:
        if c["id"] in ("Hallway_02", "Hallway_03", "Hallway_05", "Hallway_06", "Hallway_07", "Hallway_09", "Hallway_10", "Room_Airlock_02"):
            x, y = zip(*c["outline"])
            f = floor[c["deck"]]
            if c["id"] == "Hallway_06":                                            # it turns the corner to the airlock
                out.append(((-94.2, -89.6), (1.5, 4.0), (f, f + c["height"])))
                y = (-1.5, 1.5)
            reach = 7.0 if c["id"] in ("Hallway_02", "Hallway_03", "Hallway_09", "Hallway_10") else 3.0 if c["id"] == "Hallway_07" else 0           # on through the collar
            out.append(((min(x) - (reach if c["id"] == "Hallway_07" else 0), max(x)), (min(y) - (reach if min(y) < -40 else 0), max(y) + (reach if max(y) > 40 else 0)), (f, f + c["height"])))
    return np.array(out)


def pieces(P, Q, size, clear):
    """Cuts triangles (n x 3 x 3) into cells of this size and, by the ways that stay clear (axes, box along them), into what lies on each side of them. Gives the points of each convex piece."""
    while True:                                                                    # long triangles are halved until each lies in about one cell
        side = np.linalg.norm(P - np.roll(P, -1, axis=1), axis=2)
        near = np.zeros(len(P), bool)
        for R_, b in clear:
            L = P @ R_.T
            near |= ((L.min(1) < b[:, 1] + 1) & (L.max(1) > b[:, 0] - 1)).all(1)
        long = side.max(1) > np.where(near, 1.0, size / 4)
        whole = (np.floor(P.min(1) / size) == np.floor(P.max(1) / size)).all(1) & ~near
        cut = long & ~whole
        if not cut.any():
            break
        A, k = P[cut], side[cut].argmax(1)
        i = np.arange(len(A))
        a, b, c = A[i, k], A[i, (k + 1) % 3], A[i, (k + 2) % 3]
        m = (a + b) / 2
        P = np.concatenate([P[~cut], np.stack([a, m, c], 1), np.stack([m, b, c], 1)])
    c = P.mean(1)
    key = [np.floor(c / size).astype(int)]
    keep = np.ones(len(P), bool)
    for R_, b in clear:
        P, c = P @ R_.T, c @ R_.T
        gap = np.concatenate([b[:, 0] - c, c - b[:, 1]], 1)                        # how far out on each of the six sides
        face = gap.argmax(1)
        near = gap.max(1) < 5.5
        keep &= gap.max(1) > -.05
        for f in range(6):                                                         # nothing reaches over into the walk
            s = near & (face == f)
            x = P[s, :, f % 3]
            P[s, :, f % 3] = np.minimum(x, b[f, 0]) if f < 3 else np.maximum(x, b[f - 3, 1])
        P, c = P @ R_, c @ R_
        key.append(np.where(near, face, -1)[:, None])
    key = np.concatenate(key, 1)[keep]
    P = P[keep]
    _, which = np.unique(key, axis=0, return_inverse=True)
    which = which.ravel()
    order = np.argsort(which, kind="stable")
    for run in np.split(order, np.flatnonzero(np.diff(which[order])) + 1):
        yield P[run].reshape(-1, 3)


AROUND = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z], float)
AROUND /= np.linalg.norm(AROUND, axis=1)[:, None]


def corners(V):
    """The few points that show a piece's size in 26 directions."""
    return V[np.unique((V @ AROUND.T).argmax(0))]


def solids():
    """(name, section, node it rides on, points) of every convex piece."""
    clear = [(np.eye(3), b) for b in walks()] + [(np.array(R_), b) for R_, b in LOCKS]
    for name, at, d, _ in MARKS:                                                   # and what a beam emitter fires through
        if name.startswith("Muzzle"):
            R_ = np.array(frame((0, 0, 0), d).to_3x3().transposed())
            o = R_ @ np.array(at)
            clear.append((R_, np.array([[o[0] - .4, o[0] + .4], [o[1] - .4, o[1] + .4], [o[2] - .3, o[2] + 4]])))
    tri = defaultdict(list)
    for (sec, node), v, f, m in parts():
        if "Inside" in node or node.startswith(("Near_", "View_")) or node.endswith(("Wear", "Light_Safe", "Light_Unsafe", "Light", "Lights", "Floodlight")) or node.startswith(("BayField", "ReactorCell")):
            continue
        V = np.array(v, float)
        k = (sec, node if node in NODES else "")
        for n in {len(q) for q in f}:
            F = np.array([q for q in f if len(q) == n])
            for i in range(1, n - 1):
                tri[k].append(V[F[:, [0, i, i + 1]]])
    out = []
    for (sec, node), L in tri.items():
        P = np.concatenate(L)
        number = ID[sec][8:10]
        if node.startswith("Airlock"):
            continue                                                               # it has its own, in BODIES
        if node and "Gangway" not in node:
            q = corners(P.reshape(-1, 3))
            if np.ptp(q, 0).max() > .8:
                out.append((f"Collision_{node}", sec, node, q))
            continue
        size = next((s for k, s in CELL.items() if sec.startswith(k)), 12)
        n = 0
        for q in pieces(P, None, size, clear):
            if np.ptp(q, 0).max() < 1.0 or sorted(np.ptp(q, 0))[1] < .3 or np.ptp(q @ AROUND.T, 0).min() < .1:           # a rail or a lamp stops nobody
                continue
            n += 1
            out.append((f"Collision_{node}_{n}" if node else f"Collision_{number}_{n:03d}", sec, node, corners(q)))
    far = np.array([(q @ AROUND.T).max(0) for *_, q in out])                       # a piece that lies in another one adds nothing
    out = [s for i, s in enumerate(out) if s[2] or not ((far[i] <= far + .2).all(1) & (far.sum(1) > far[i].sum() + 1e-6)).any()]
    (x0, x1), (y0, y1), (z0, z1) = BAY
    for name, a, b in (("Floor", (x0, y0, z0 - .8), (x1, y1, z0)), ("Roof", (x0, y0, z1), (x1, y1, z1 + .8)), ("Side_P", (x0, y0 - .8, z0), (x1, y0, z1)), ("Side_S", (x0, y1, z0), (x1, y1 + .8, z1)),
                       ("Back_P", (x0 - .5, y0, z0), (x0, -1.3, z1)), ("Back_S", (x0 - .5, 1.3, z0), (x0, y1, z1)), ("Back_Top", (x0 - .5, -1.3, z0 + 2.8), (x0, 1.3, z1)),
                       ("Front_P", (x1, y0, z0), (x1 + .4, -14, z1)), ("Front_S", (x1, 14, z0), (x1 + .4, y1, z1)), ("Front_Top", (x1, -14, -1.0), (x1 + .4, 14, z1)),
                       *((f"Crates_{i + 1:02d}", c - h, c + h) for i, (c, h) in enumerate(CRATES))):
        out.append((f"Collision_Bay_{name}", CORE, "", np.array([(x, y, z) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])], float)))
    return out + BODIES


def triggers():
    """Where something starts: a ship lies in a berth (01, 02), or a shuttlecraft stands on a pad (03, 04)."""
    ship = TIP + REACH
    for n, s, sec in ((1, -1, CORE), (2, 1, "Berth_Aft")):
        a, b = sorted((s * ship, s * (ship + 2 * SHIP_PORT[0])))
        yield f"Trigger_{n:02d}", sec, (-52, a, -25), (52, b, 25)
    for n, y in ((3, -7.0), (4, 7.0)):
        yield f"Trigger_{n:02d}", CORE, (131.0, y - 6.2, -10.6), (149.0, y + 6.2, -2.8)


def unseen(sec_ob, made):
    """The shapes for the game's physics, as objects beside what they stand for."""
    import bmesh

    def put(name, sec, ride, q):
        bm = bmesh.new()
        base = NODES[ride]["pivot"] if ride else Vector()
        for p in q:
            bm.verts.new(Vector(p) - base)
        hull = bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.delete(bm, geom=[g for g in {*hull["geom_interior"], *hull["geom_unused"]} if isinstance(g, bmesh.types.BMVert)], context="VERTS")
        me = bpy.data.meshes.new(name)
        for f in bm.faces:
            f.smooth = True                                                        # corners are stored once
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(name, me)
        ob.parent, ob.hide_render = made[(sec, ride)] if ride else sec_ob[sec], True
        bpy.context.collection.objects.link(ob)
    S = solids()
    for name, sec, ride, q in S:
        put(name, sec, ride, q)
    for name, sec, a, b in triggers():
        put(name, sec, "", [(x, y, z) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])])
    print("SOLID", len(S), "pieces", flush=True)


def pose(made, moved=()):
    """Puts every moving part at rest, or at the end of its clip if the clip is named."""
    for (sec, node), ob in made.items():
        if node in NODES:
            n = NODES[node]
            at, q = n["moved"] if n["clip"] in moved and not n.get("backward") else n.get("rest", (n["pivot"], None))
            if n.get("backward") and n["clip"] in moved:
                at, q = n["moved"]
            ob.rotation_mode = "QUATERNION"
            ob.location, ob.rotation_quaternion = at - (NODES[n["parent"]]["pivot"] if n.get("parent") else Vector()), q or Quaternion()


def clips(made):
    """One simple move for each clip, and the Idle that never stops: ten seconds, and the end meets the beginning."""
    for (sec, node), ob in made.items():
        if node in NODES and NODES[node]["clip"] == "Idle" and node.startswith(("SensorRing", "WorkPod")):
            n = NODES[node]
            act = bpy.data.actions.new(f"Idle_{node}")
            ob.animation_data_create().action = act
            ob.rotation_mode = "QUATERNION"
            for i in range(13):
                a = T * i / 12
                if node == "SensorRing":                                           # its six arms are alike, so a sixth of a turn loops
                    ob.rotation_quaternion = Quaternion((0, 0, 1), rad(5 * i))
                else:                                                              # a pod holds its place by small corrections
                    k = int(node[-2:])
                    ob.location = n["pivot"] + Vector((.10 * sin(a + k), .08 * sin(2 * a + k), .14 * cos(a + 2 * k)))
                    ob.rotation_quaternion = Quaternion((.3, .2, 1), rad(1.5) * sin(a + 1.3 * k))
                    ob.keyframe_insert("location", frame=1 + 20 * i)
                ob.keyframe_insert("rotation_quaternion", frame=1 + 20 * i)
            for c in act.fcurves:
                for q in c.keyframe_points:
                    q.interpolation = "LINEAR" if node == "SensorRing" else "BEZIER"
            ob.animation_data.action = None
            tr = ob.animation_data.nla_tracks.new()
            tr.name = "Idle"
            tr.strips.new("Idle", 1, act)
    for (sec, node), ob in made.items():
        if node not in NODES or NODES[node]["clip"] in ("", "Idle"):
            continue
        n = NODES[node]
        ends = [n.get("rest", (n["pivot"], None)), n["moved"]]
        if n.get("backward"):
            ends = ends[::-1]
        act = bpy.data.actions.new(f"{n['clip']}_{node}")
        ob.animation_data_create().action = act
        ob.rotation_mode = "QUATERNION"
        for t, (at, q) in [(t, (n["pivot"] + d, None)) for t, d in n["steps"]] if n.get("steps") else zip((1, 121), ends):
            ob.location, ob.rotation_quaternion = at, q or Quaternion()
            ob.keyframe_insert("location", frame=t)
            ob.keyframe_insert("rotation_quaternion", frame=t)
        ob.animation_data.action = None
        tr = ob.animation_data.nla_tracks.new()
        tr.name = n["clip"]
        tr.strips.new(n["clip"], 1, act)
    pose(made)


# ---------------------------------------------------------------- traces of use
PAD_M = 10.8                                     # the side of a landing pad's picture


def noise(n, scale, seed, stretch=1.0):
    """Seamless noise, zero mean and unit spread."""
    fy, fx = np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n, indexing="ij")
    f = np.hypot(fy * stretch, fx)
    amp = np.where(f > 0, 1 / (1 + (f / scale) ** 2) ** 1.25, 0)
    a = np.fft.ifft2(amp * np.exp(1j * np.random.default_rng(seed).uniform(0, T, (n, n)))).real
    return (a - a.mean()) / a.std()


def painted(name, px, alpha=False, form="JPEG"):
    """An image for the .glb out of an array, height by width by 3 or 4, sRGB from 0 to 1."""
    h, w, c = px.shape
    img = bpy.data.images.new(name, w, h, alpha=alpha)
    q = np.ones((h, w, 4), np.float32)
    q[..., :c] = np.clip(px, 0, 1)
    img.pixels.foreach_set(q.ravel())
    img.filepath_raw, img.file_format = f"{bpy.app.tempdir}{name}.{'jpg' if form == 'JPEG' else 'png'}", form
    img.save(quality=88) if form == "JPEG" else img.save()
    img = bpy.data.images.load(img.filepath_raw)
    img.pack()
    return img


def strokes(n, number, seed, long, wide, slant=math.pi):
    """Scratches, 0 to 1, seamless. long, wide: in pixels."""
    dice, out = np.random.default_rng(seed), np.zeros((n, n))
    for _ in range(number):
        x, y, a, l, w, v = *dice.uniform(0, n, 2), dice.uniform(-.5, .5) * slant, dice.exponential(long) + 4, dice.uniform(*wide), dice.uniform(.3, 1)
        t = np.linspace(-l / 2, l / 2, int(l * 2) + 2)
        bend = dice.uniform(-.25, .25) * t ** 2 / max(l, 1)
        for o in np.arange(-w / 2, w / 2 + .01, .5):
            i, j = (y + t * sin(a) + (o + bend) * cos(a)).astype(int) % n, (x + t * cos(a) - (o + bend) * sin(a)).astype(int) % n
            out[i, j] = np.maximum(out[i, j], v * np.clip((1 - abs(t) / (l / 2 + 1)) * 4, 0, 1))
    return out


def worn_picture(kind, n=2048):
    """hull: 8 x 8 cells of plate that have met dust and small stones for decades. coat: 2.4 m of paint or metal that is touched, bumped and scraped."""
    if kind == "coat":
        n = 1024
        rub, chips = strokes(n, 260, 5, 22, (.5, 2)), strokes(n, 90, 6, 3, (1, 4))
        tone = .89 + .016 * noise(n, 5, 21) + .010 * noise(n, 40, 22) - .05 * np.clip(noise(n, 9, 23) - .8, 0, 1.5) - .13 * rub * np.clip(noise(n, 6, 24) + .6, 0, 1) + .10 * chips
        return painted("coat_worn", np.repeat(tone[..., None], 3, 2) * (1, .995, .98))
    img = bpy.data.images.load(f"{PICTURES}/hull_color.jpg", check_existing=True)
    px = np.zeros(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(px)
    px = np.tile(px.reshape(img.size[1], img.size[0], 4)[..., :3], (2, 2, 1))
    px = px[:px.shape[0] // 2 * 2, :px.shape[1] // 2 * 2].reshape(px.shape[0] // 2, 2, px.shape[1] // 2, 2, 3).mean((1, 3))
    n = len(px)
    dice, dark, light = np.random.default_rng(4), np.zeros((n, n)), np.zeros((n, n))
    for _ in range(230):                                                           # a crater is dark, and its rim is bare
        cx, cy, size = *dice.uniform(0, n, 2), min(13, 1.3 / dice.random() ** .5)
        m = int(3 * size) + 1
        Y, X = np.mgrid[int(cy) - m:int(cy) + m + 1, int(cx) - m:int(cx) + m + 1]
        t = np.arctan2(Y - cy, X - cx)
        d = np.hypot(Y - cy, X - cx) / size * (1 + .14 * np.sin(3 * t + cx) + .10 * np.sin(5 * t + cy))
        w = Y % n, X % n
        dark[w] = np.maximum(dark[w], np.clip((1 - d) * 3, 0, 1) * .60)
        light[w] = np.maximum(light[w], np.exp(-((d - 1.25) / .28) ** 2) * .07)
    tone = .965 - .030 * np.clip(noise(n, 4, 1) + .3, 0, 2) - .010 * noise(n, 30, 2) - .14 * strokes(n, 170, 9, 60, (.5, 1.5)) - dark + light
    return painted("hull_worn", px * tone[..., None] * (1, .996, .985))


def pad_picture(n=1024):
    """Where shuttlecraft land: soot under the drives, and what their gear has scraped."""
    y, x = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n), indexing="ij")
    soot = sum(np.clip(1 - np.hypot((x - a) / 1.0, (y - b) / .62) * 1.25, 0, 1) ** 1.3 for a, b in ((.28, -.30), (.28, .30)))
    edge = np.clip((1 - np.maximum(abs(x), abs(y))) * 6, 0, 1)
    gear = strokes(n, 150, 31, 70, (1, 4), .5) * np.clip(1.15 - np.hypot(x, y), 0, 1)
    tone = .93 + .02 * noise(n, 6, 32) + .012 * noise(n, 60, 33) - edge * (.62 * np.clip(soot * (1 + .25 * noise(n, 9, 34)), 0, 1) + .34 * gear)
    return painted("landing_pad", np.repeat(np.clip(tone, .05, 1)[..., None], 3, 2) * (1, .985, .96))


def soot_picture(n=512):
    """What a thruster leaves round its mouth, fading out to nothing."""
    y, x = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n), indexing="ij")
    r = np.hypot(x, y)
    a = np.clip(1.05 - r * 1.1, 0, 1) ** 1.6 * (1 + .30 * noise(n, 8, 6)) * .60 * np.clip((1 - r) * 5, 0, 1)
    px = np.full((n, n, 4), .17) * (1, .96, .90, 0)
    px[..., 3] = np.round(np.clip(a, 0, 1) * 42) / 42                              # few shades pack far smaller, and nobody can tell
    return painted("soot", px, True, "PNG")


def weather():
    """Soot round the thrusters, and where the tugs start and stop. A patch is seen from outside along d and lies 2 cm over the hull, on smooth plate only. All other wear is painted into the plates."""
    V, F, own = [], [], []
    for (sec, node), v, f, m in parts():
        if node in NODES or node.startswith(("Bay_01_Guide", "BayField", "Near_")) or node.endswith("Light"):
            continue
        n = len(V)
        V += v
        F += [[i + n for i in q] for q in f]
        own += [sec] * len(f)
    tree = BVHTree.FromPolygons(V, F)
    dice = random.Random(21)
    laid = 0

    def patch(c, d, size, far, whole=0.0):
        """c: a place outside the hull, d: the way to it. whole: the share of it that must find one smooth surface, or nothing is laid."""
        nonlocal laid
        d = Vector(d).normalized()
        M = frame(c, -d) @ Matrix.Rotation(dice.random() * T, 4, "Z")
        n = max(4, round(size / .5))
        hit = {}
        for i in range(n + 1):
            for j in range(n + 1):
                p, normal, k, l = tree.ray_cast(M @ Vector(((i / n - .5) * size, (j / n - .5) * size, 0)), d, far)
                if p is not None and normal.dot(d) < -.6:
                    hit[(i, j)] = p + normal * .026, l, own[k]
        held = []
        for i in range(n):
            for j in range(n):
                q = [hit.get(k) for k in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
                if None not in q and max(h[1] for h in q) - min(h[1] for h in q) < .5 * size / n and len({h[2] for h in q}) == 1:
                    held.append((i, j, q[0][2]))
        if len(held) < whole * n * n or not held:
            return False
        for sec in {h[2] for h in held}:
            at, faces, spot = {}, [], []
            for i, j, own_ in held:
                if own_ == sec:
                    q = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                    faces.append([at.setdefault(k, len(at)) for k in q])
                    spot.append([(a / n, b / n) for a, b in q])
            add((sec, f"{ID[sec]}_Wear"), [hit[k][0] for k in at], faces, WEAR, spot)
        laid += 1
        return True
    for name, at, d, sec in MARKS:
        if name.startswith("RCS"):
            patch(at + d * 2, -d, 5.5, 6)
    for name, n in NODES.items():
        if name.startswith("Tug_"):                                                # the tugs start and stop under the lintel
            places = [(x, y) for x in (-7.5, -6, -4.5, -3, -1.5, 0, 1.5, 3, 4.5, 6, 7.5) for y in range(-9, 10)]
            dice.shuffle(places)
            left = 3
            for x, y in places:
                left -= left > 0 and patch(n["pivot"] + Vector((x, y, -3)), (0, 0, 1), 3.4, 24, .97)
    print("SOOT", laid, "patches", flush=True)


# ---------------------------------------------------------------- what the shape has to do, measured
def check():
    V, F, who = [], [], []
    for (sec, node), v, f, m in parts():
        if node.startswith(("BayField", "Near_", "View_")) or node.endswith("_Wear") or "Inside" in node or node in NODES and NODES[node]["clip"] in ("Scan", "Bulkheads_Close", "BlastDoors_Close"):
            continue
        n = len(V)
        if node in NODES:
            o = NODES[node]
            at, q = o.get("rest", (o["pivot"], None))
            v = [at + ((q or Quaternion()) @ (Vector(p) - o["pivot"])) for p in v]
        V += [tuple(p) for p in v]
        F += [[i + n for i in q] for q in f]
        who += [f"{ID[sec]} {node}".strip()] * len(f)
    t = BVHTree.FromPolygons(V, F)
    out = {}
    W = [(m["n"], m["at"], m["out"]) for m in LAYOUT if m["n"]]
    P = []
    for k in range(48):
        for z in (0, 1.6, 4.6, 6.2):
            p = on_hall(7.5 * k + 3.75, z)
            if not near_road(p, 6.1):
                P.append((3, p, hall_out(p)))
    for name, rows_ in (("homes", W), ("promenade", P)):
        sky, near = 0, []
        for m, p, d in rows_:
            sky += sum(t.ray_cast(p + d * .6, v, 900)[0] is None for v in cone(d, 55, 48)) / 48
            h = t.ray_cast(p + d * .6, d, 900)
            if h[0] is not None:
                near.append((round(h[3], 1), who[h[2]], [round(c) for c in p]))
        near.sort(key=lambda x: x[0])
        out[f"view from the {name}"] = f"{sum(m for m, *_ in rows_)} windows, open sky fills {100 * sky / len(rows_):.0f}% of the 110 degree view on average; nearest things straight ahead: {near[:3]}"
    homes_, cabins = sum(m["kind"] == "family" for m in LAYOUT), 2 * sum(m["kind"] == "pair" for m in LAYOUT)
    boats = sum(n.startswith("Escape") for n, *_ in MARKS)
    out["people"] = f"{homes_} family homes and {cabins} cabins: about {round(homes_ * 2.6 + cabins * 1.2, -1):.0f} people; {boats} lifeboats"
    dirs = cone((0, 0, 1), 180, 3000)
    seen = [0] * 3000
    for n, at, d, sec in MARKS:
        if n.startswith("Muzzle"):
            base = NODES[f"Turret_{n[-2:]}"]["pivot"]
            up = next(q for p, q, _ in TURRETS if (p - base).length < 3)
            for i, v in enumerate(dirs):
                if v.dot(up) > -.12 and t.ray_cast(base + up * 3.2 + v * 6.5, v, 1200)[0] is None:
                    seen[i] += 1
    out["beams"] = f"{100 * sum(s > 0 for s in seen) / 3000:.1f}% of all directions covered, {100 * sum(s > 1 for s in seen) / 3000:.1f}% by two or more, {len(TURRETS)} emitters"
    bad = []
    for n, at, d, sec in MARKS:
        r = {"Escape": 1.6, "Airlock": .6, "Tractor": .6, "Port": 1.2, "RCS": .5}.get(n.split("_")[0])
        if r:
            s = d.orthogonal().normalized()
            hits = [t.ray_cast(at + d * .6 + o, d, 900) for o in [Vector()] + [Quaternion(d, T / 8 * i) @ s * r for i in range(8)]]
            hits = [(h[3], who[h[2]]) for h in hits if h[0] is not None]
            if hits:
                bad.append(f"{n} ({min(hits)[0]:.0f} m, {min(hits)[1]})")
    out["paths blocked"] = bad or "none"
    zs = [p for _, v, f, m in parts() for p in v]
    out["size"] = [[round(min(p[i] for p in zs), 1), round(max(p[i] for p in zs), 1)] for i in range(3)]
    tri = {k: sum(len(q) - 2 for (s, n), v, f, m in parts() if ("Inside" in n or n.startswith("View_")) == (k == "insides") for q in f) for k in ("hull", "insides")}
    surf = {k: len(set(m)) for k, v, f, m in parts()}
    out["parts used many times"] = f"{len(SHAPES)} shapes, {len(USES)} uses"
    out["triangles"], out["sections"], out["surfaces"], out["surfaces without insides"] = tri, len({s for s, n in GEO}), sum(surf.values()), sum(c for (s, n), c in surf.items() if "Inside" not in n and not n.startswith("View_"))
    return out


# ---------------------------------------------------------------- pictures
def stage(samples):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg, co, vo, ra = nt.nodes["Background"], nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeTexVoronoi"), nt.nodes.new("ShaderNodeValToRGB")
    vo.inputs["Scale"].default_value = 210
    e = ra.color_ramp.elements
    e[0].color, e[1].position, e[1].color = (1, 1, 1, 1), .05, (.0035, .005, .010, 1)
    nt.links.new(co.outputs["Generated"], vo.inputs["Vector"])
    nt.links.new(vo.outputs["Distance"], ra.inputs[0])
    nt.links.new(ra.outputs[0], bg.inputs[0])
    sc.render.engine, sc.cycles.device = "CYCLES", "GPU"
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "OPTIX"
    p.get_devices()
    for d in p.devices:
        d.use = d.type == "OPTIX"
    sc.cycles.samples, sc.cycles.use_denoising = samples, True
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    sc.use_nodes = True
    ct = sc.node_tree
    g = ct.nodes.new("CompositorNodeGlare")
    g.glare_type = "BLOOM"
    g.inputs["Strength"].default_value, g.inputs["Threshold"].default_value, g.inputs["Size"].default_value = .25, 1.2, .4
    ct.links.new(ct.nodes["Render Layers"].outputs["Image"], g.inputs["Image"])
    ct.links.new(g.outputs["Image"], ct.nodes["Composite"].inputs["Image"])


def suns(cam_dir, flip=1, fill=.35):
    """Warm key from the upper left of the picture, cool rim from behind."""
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    d = Vector(cam_dir).normalized()
    up = Vector((0, 0, 1))
    right = (-d).cross(up).normalized()                                         # picture right
    up = right.cross(-d)
    for v, e, c in ((d * .75 - right * .75 + up * .75, 4.4, (1, .95, .88)), (-d * .8 + right * .8 + up * .1, 2.6, (.45, .6, 1)), (d * .5 + right * .7 - up * .7, fill, (.6, .7, 1))):
        l = bpy.data.lights.new("Sun", "SUN")
        l.energy, l.color, l.angle = e, c, .01
        o = bpy.data.objects.new("Sun", l)
        o.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(o)


def camera(d, lens=60, pts=None, back=1.04, at=None, eye=None):
    sc = bpy.context.scene
    cam = sc.camera
    if cam is None:
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        bpy.context.collection.objects.link(cam)
        sc.camera = cam
    cam.data.clip_end, cam.data.clip_start, cam.data.lens = 5000, .05, lens
    d = Vector(d).normalized()
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    if eye is not None:
        cam.location = Vector(eye)
        bpy.context.view_layer.update()
        return cam
    cam.location = d * 300
    bpy.context.view_layer.update()
    pts = pts or [o.matrix_world @ Vector(c) for o in bpy.context.scene.objects if o.type == "MESH" and not o.hide_render for c in o.bound_box]
    loc, _ = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), [x for p in pts for x in p])
    mid = sum(pts, Vector()) / len(pts)
    cam.location = mid + (loc - mid) * back
    bpy.context.view_layer.update()
    return cam


def shoot(out, name):
    bpy.context.scene.render.filepath = f"{out}/{name}.png"
    bpy.ops.render.render(write_still=True)
    print("PICTURE", name, flush=True)


def put(path, at, turn=0, keep=None):
    """A finished model as a prop."""
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in old]
    for o in new:
        if o.type == "MESH" and (o.name.lower().startswith(("collision", "trigger")) or keep and not keep(o.name)):
            o.hide_render = True
    top = [o for o in new if o.parent is None]
    for o in top:
        o.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(turn, 4, "Z") @ o.matrix_world
    bpy.context.view_layer.update()
    return new


def label_points(rows):
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene
    out = []
    for text, p in rows:
        q = world_to_camera_view(sc, sc.camera, Vector(p))
        out.append([text, round(q.x * 1600), round((1 - q.y) * 900)])
    return out


VIEWS = {"fore": (-.62, -1, .16), "aft": (.85, .80, .22), "upside_down": (-.62, -1, .16), "front": (-.05, -1, .04), "side": (1, -.02, .05), "top": (.05, -.1, 1), "docked": (-.85, -.80, .30), "docked_aft": (.45, 1, .12)}
CLOSE = {"berth": ((34, -78, 14), (0, -44, 0), 30), "leaf": ((96, -150, 40), (165, -110, 60), 30), "tip": ((-150, -60, 20), (-80, 0, -6), 40), "gate": ((250, -60, 40), (140, 0, 4), 45),
         "lintel": ((-120, -150, 262), (48, 0, 306), 34), "joint": ((40, -110, 262), (112, 0, 304), 30), "tugs": ((70, -46, 262), (26, 0, 286), 30), "watch": ((-96, -60, 288), (-44, 0, 312), 40), "armor": ((236, -66, 150), (150, -118, 128), 30), "town": ((92, -110, 110), (160, -120, 104), 26), "heel": ((20, 130, 150), (122, 50, 118), 34), "reactor": ((60, -130, -80), (122, 0, -110), 50), "harbor": ((-64, -92, -6), (110, -10, 120), 16), "promenade_outside": ((-46, -92, 18), (0, -20, 2), 40)}
ROOM_COLORS = dict(promenade=(.75, .48, .06), control=(.10, .25, .55), meeting=(.18, .50, .10), medical=(.08, .45, .30), cargo=(.35, .24, .15), airlock=(.12, .50, .65), security=(.55, .09, .07), guest_quarters=(.50, .35, .75),
                   arrivals=(.25, .45, .7), transporter=(.70, .20, .42), other=(.85, .38, .10), hallway=(.75, .76, .78), lift=(.12, .14, .18), ladder=(.3, .33, .38))


def dock_ship(path, n):
    """The ship as she lies in berth n: bow to the heart."""
    w = WAYS["fore" if n == 1 else "aft"]
    return put(path, w * (TIP + REACH + SHIP_PORT[0]), 0 if w.y > 0 else math.pi)


def person(at, turn, path="common-resolve/crew/officer_slate.glb"):
    new = put(f"{ROOT}/{path}", at, turn)
    for o in new:
        if o.type == "ARMATURE" and o.animation_data:                               # standing, not with the arms spread for export
            for t in list(o.animation_data.nla_tracks):
                t.mute = t.name != "Idle"
                t.is_solo = t.name == "Idle"
            o.animation_data.action = None
    bpy.context.scene.frame_set(10)
    return new


def picture(name, out, root, secs, made, ship):
    import bmesh
    pose(made)
    bpy.context.view_layer.update()
    hull = lambda step=40: [ob.matrix_world @ Vector(v.co) for (s, n), ob in made.items() if "Inside" not in n for v in list(ob.data.vertices)[::step]]   # noqa: E731
    if name in CLOSE:
        eye, look, lens = CLOSE[name]
        d = Vector(eye) - Vector(look)
        suns(d, fill=.9)
        camera(d, lens, eye=eye)
        shoot(out, name)
    elif name in VIEWS:
        new = []
        if name.startswith("docked"):
            pose(made, {f"Berth_{n:02d}_{c}" for n in (1, 2) for c in ("Gangway_Extend", "Clamps_Close")})
            new = dock_ship(ship, 1) + dock_ship(ship, 2)
        root.rotation_euler = (0, math.pi, 0) if name == "upside_down" else (0, 0, 0)
        bpy.context.view_layer.update()
        pts = hull() + [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" and not o.hide_render for c in o.bound_box]
        suns(VIEWS[name])
        camera(VIEWS[name], 60, pts, 1.05)
        shoot(out, name)
        root.rotation_euler = (0, 0, 0)
        for o in new:
            bpy.data.objects.remove(o)
    elif name == "bay":
        new = put(f"{HERE}/good_errand.glb", (85 + BAY_X, 7.0, -10.6 + 2.26), math.pi / 2) + put(f"{HERE}/good_errand.glb", (106 + BAY_X, -7.0, -10.6 + 4.2), -math.pi / 2)
        new += person((79.3 + BAY_X, -1.2, -10.6), math.pi / 2)
        eye, look = Vector((70.2 + BAY_X, -3.2, -7.2)), Vector((95 + BAY_X, 1.0, -7.2))
        suns(eye - look, fill=1.0)
        camera(eye - look, 20, eye=eye)
        shoot(out, name)
        for o in new:
            bpy.data.objects.remove(o)
    elif name == "mouth":
        new = put(f"{HERE}/good_errand.glb", (85 + BAY_X, 7.0, -10.6 + 2.26), math.pi / 2) + put(f"{HERE}/good_errand.glb", (112 + BAY_X, -7.0, -10.6 + 4.2), -math.pi / 2) + person((91.5 + BAY_X, -.4, -10.6), math.pi / 2)
        eye, look = Vector((128 + BAY_X, -17, .5)), Vector((93 + BAY_X, .5, -5.0))
        suns(eye - look, fill=1.0)
        camera(eye - look, 32, eye=eye)
        shoot(out, name)
        for o in new:
            bpy.data.objects.remove(o)
    elif name == "promenade":
        a = 62.0
        new = person(on_hall(a, 0, 32.2) + Vector((0, 0, -1.6)), rad(a) + 0)
        p = on_hall(a + 7.6, -1.95, R + 1.9)
        new += put(f"{HERE}/human_eva.glb", p, rad(a + 9) + math.pi)
        eye, look = on_hall(a - 9, 0, R + 10.5) + Vector((0, 0, 2.4)), on_hall(a + 2.5, 0, R) + Vector((0, 0, 2.2))
        suns(eye - look, fill=1.1)
        camera(eye - look, 30, eye=eye)
        shoot(out, name)
        for o in new:
            bpy.data.objects.remove(o)
    elif name in ("inside", "gallery", "scanner"):
        person_at = {"inside": [(38, 30.6, -1.6, 2.2), (33, 24.3, 3.0, 2.6), (62, 29.5, -1.6, .8)], "gallery": [(-54, 25.6, 3.0, -2.2), (-50, 30.5, -1.6, 2), (-57, 29.6, -1.6, 1)], "scanner": []}[name]
        new = []
        if name == "gallery":                                                      # a ship lies in berth 1
            pose(made, {"Berth_01_Gangway_Extend", "Berth_01_Clamps_Close"})
            new = dock_ship(ship, 1)
        for (a, r, z, turn), who in zip(person_at, ("common-resolve/crew/officer_slate.glb", "common-resolve/crew/officer_plum.glb", "common-resolve/crew/officer_moss.glb")):
            new += person(on_hall(a, 0, r) + Vector((0, 0, z)), rad(a) + turn, who)
        if name == "scanner":
            new = person((4.2, -19.6, -10.6), math.pi) + person((-9.2, -15.0, -10.6), 0, "common-resolve/crew/officer_moss.glb")
        eye, look, lens = {"inside": (on_hall(14, 0, 27.6) + Vector((0, 0, .2)), on_hall(60, 0, 33) + Vector((0, 0, 3.6)), 17), "gallery": (on_hall(-74, 0, 24.3) + Vector((0, 0, 4.9)), on_hall(-34, 0, 33) + Vector((0, 0, 3.6)), 17),
                           "scanner": (Vector((8.5, -9.0, -8.2)), Vector((-1.5, -21, -9.1)), 18)}[name]
        suns(Vector((.8, .55, .35)) if name == "inside" else eye - look, fill=.8)                 # the homes' wall lies in shadow: their own lights show
        camera(eye - look, lens, eye=eye)
        shoot(out, name)
        for o in new:
            bpy.data.objects.remove(o)
    elif name == "cutaway":
        whole, plans, rows_ = [], [], []
        for (s, n), ob in made.items():                                            # the near half goes, except for the sensor mast and the reactor
            if n.startswith("BayField") or s in ("Sensors", "Reactor_Head", "Reactor_Mast", "Pier"):
                continue
            whole.append((ob, ob.data))
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            ob.data = ob.data.copy()
            M = ob.matrix_world.inverted()
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=M @ Vector((0, -.2, 0)), plane_no=M.to_3x3() @ Vector((0, -1, 0)), clear_outer=True)
            bm.to_mesh(ob.data)
            bm.free()
        for r in PLAN["rooms"] + PLAN["connectors"]:
            z = [FLOOR[i] for i in r["stops"]] if "stops" in r else [r.get("floor", FLOOR.get(r.get("deck")))]
            lo, hi = min(z), max(z) + r["height"]
            o = [Vector(p) for p in r["outline"]]
            me = bpy.data.meshes.new(r["id"])
            bm = bmesh.new()
            from mathutils.geometry import tessellate_polygon
            vs = [[bm.verts.new((*p, h)) for p in o] for h in (lo + .02, hi - .05)]
            for a, b, c in tessellate_polygon([[Vector((*p, 0)) for p in o]]):
                for k in (0, 1):
                    if len({a, b, c}) == 3:
                        try:
                            bm.faces.new((vs[k][a], vs[k][b], vs[k][c]))
                        except ValueError:
                            pass
            for i in range(len(o)):
                j = (i + 1) % len(o)
                if (o[i] - o[j]).length > 1e-4:
                    bm.faces.new((vs[0][i], vs[0][j], vs[1][j], vs[1][i]))
            if r["id"] == "Room_Promenade":                                         # cut as well, so that the rooms inside the ring show
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, -.2, 0), plane_no=(0, -1, 0), clear_outer=True)
            bm.to_mesh(me)
            bm.free()
            m = bpy.data.materials.new(r["id"])
            m.use_nodes = True
            b = m.node_tree.nodes["Principled BSDF"]
            c = ROOM_COLORS[r["kind"]]
            b.inputs["Base Color"].default_value = b.inputs["Emission Color"].default_value = (*c, 1)
            b.inputs["Emission Strength"].default_value = .25
            me.materials.append(m)
            ob = bpy.data.objects.new("Plan_" + r["id"], me)
            bpy.context.collection.objects.link(ob)
            plans.append(ob)
            if r["id"].startswith("Room_") and r["id"] != "Room_Promenade":
                xs, ys = [p.x for p in o], [p.y for p in o]
                rows_.append((r["id"][5:].replace("_", " "), ((min(xs) + max(xs)) / 2, min(ys), (lo + hi) / 2)))
        rows_.append(("Promenade", (-29, 0, 2.5)))
        rows_ += [("Post", (POST_X, 0, 70)), ("Outer collar", (-PIER, 0, -TUBE_Z)), ("Threshold", (-60, 0, -18))]
        d = Vector((-.10, -1, .13))
        suns(d, fill=1.5)
        pts = [Vector((x, 0, z)) for x in (-112, 160) for z in (-58, 96)]
        camera(d, 80, pts, 1.0)
        json.dump(label_points(rows_), open(f"{out}/{name}.json", "w"))
        shoot(out, name)
        for ob, me in whole:
            ob.data = me
        for ob in plans:
            bpy.data.objects.remove(ob)
    elif name == "exploded":
        rows_ = []
        for s, e in secs.items():
            P = [Vector(v) for (q, n), (V, *_) in GEO.items() if q == s and "Inside" not in n for v in V[::30]]
            lo, hi = (Vector([g(p[i] for p in P) for i in range(3)]) for g in (min, max))
            c = (lo + hi) / 2
            o = Vector()
            if s.startswith("Leaf"):
                o = Vector((math.copysign(34, c.x), c.y * .75, c.z * .55))
            elif s.startswith("Foot"):
                o = Vector((c.x * .8, c.y * .8, -16))
            elif s in ("Arm_Starboard", "Hub_Starboard", "Pier"):
                o = Vector(({"Arm_Starboard": -14, "Hub_Starboard": -46, "Pier": -62}[s], 0, 0))
            elif s != CORE:
                o = dict(Crown=Vector((0, 0, 14)), Sensors=Vector((0, 0, 24)), Reactor_Mast=Vector((0, 0, -32)), Reactor_Head=Vector((0, 0, -42)), Berth_Aft=Vector((0, 26, 0)))[s]
            e.location = o
            rows_.append((ID[s], c + o))
        bpy.context.view_layer.update()
        d = Vector((.55, -1, .42))
        suns(d, fill=1.6)
        camera(d, 70, hull(60), 1.04)
        json.dump(label_points(rows_), open(f"{out}/{name}.json", "w"))
        shoot(out, name)
        for e in secs.values():
            e.location = (0, 0, 0)


def keep(path, made, secs):
    """Saves what was built, so that pictures can be taken without building again."""
    row = lambda p: None if p is None else [list(p[0]), list(p[1]) if p[1] else None]                 # noqa: E731
    bpy.context.scene["station"] = json.dumps(dict(
        made=[(s, n, ob.name) for (s, n), ob in made.items()], secs={s: e.name for s, e in secs.items()},
        nodes={k: {**{q: v for q, v in n.items() if q in ("sec", "clip", "backward")}, "parent": n.get("parent"), "pivot": list(n["pivot"]), "moved": row(n["moved"]), "rest": row(n.get("rest"))} for k, n in NODES.items()}))
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=False)


def fetch(path):
    bpy.ops.wm.open_mainfile(filepath=path)
    d = json.loads(bpy.context.scene["station"])
    row = lambda p: (Vector(p[0]), Quaternion(p[1]) if p[1] else None)            # noqa: E731
    for k, n in d["nodes"].items():
        NODES[k] = {**{q: v for q, v in n.items() if q not in ("pivot", "moved", "rest")}, "pivot": Vector(n["pivot"]), "moved": row(n["moved"]), **({"rest": row(n["rest"])} if n["rest"] else {})}
    return bpy.data.objects["OpenDoor"], {s: bpy.data.objects[n] for s, n in d["secs"].items()}, {(s, n): bpy.data.objects[o] for s, n, o in d["made"]}


def main():
    A = sys.argv[sys.argv.index("--") + 1:]
    opt = dict(a.split("=", 1) for a in A if "=" in a)
    A = [a for a in A if "=" not in a]
    ship = opt.get("ship", f"{HERE}/common_resolve.glb")
    out, what = os.path.abspath(A[0]), A[1:] or ["check"]
    os.makedirs(out, exist_ok=True)
    if "from" in opt:
        root, secs, made = fetch(opt["from"])
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        build()
        root, secs, made = objects(materials())
    pose(made)
    if "keep" in what:
        keep(f"{out}/open_door.blend", made, secs)
    if "check" in what:
        res = check()
        json.dump(res, open(f"{out}/check.json", "w"), indent=1)
        for k, v in res.items():
            print("CHECK", k, v)
    if "whole" in what:
        clips(made)
        unseen(secs, made)
        bpy.ops.export_scene.gltf(filepath=f"{out}/open_door.glb", export_apply=True, export_yup=True, export_animation_mode="NLA_TRACKS", export_extras=True, export_lights=True, export_import_convert_lighting_mode="SPEC")
    pictures = [w for w in what if w.split(":")[0] in VIEWS or w.split(":")[0] in CLOSE or w.split(":")[0] in ("bay", "mouth", "promenade", "inside", "gallery", "scanner", "cutaway", "exploded")]
    if pictures:
        stage(int((pictures[0].split(":") + ["96"])[1]))
        for w in pictures:
            picture(w.split(":")[0], out, root, secs, made, ship)


main()
