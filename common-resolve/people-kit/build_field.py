"""Builds the human field outfit and its gear for people_kit.py, on the civilians' body and the officers' arm positions.

    python ..\\..\\tools\\run_blender.py build_field.py

Writes field/outfit.glb and field/<gear>.glb. The hat is fitted around every face and cropped haircut in human_kit.glb, so
build the kit once without the hat if there is none yet. Metres, feet on the origin, facing -Y in Blender.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "civilians"))
from build_civilians import ARM_DIR, FRONT, H, SKIRT, TRUNK, Person, at_z, band, catmull, clamp, lerp, neckline, surf

OUT = os.path.join(HERE, "field")
os.makedirs(OUT, exist_ok=True)
JACKET = [(.872, .199, .160, -.004), (.890, .201, .161, -.004), (.94, .197, .153, -.001), (1.00, .193, .146, 0), (1.06, .184, .138, -.001), (1.12, .180, .132, -.003), (1.22, .183, .132, -.007), (1.32, .187, .132, -.007),
          (1.40, .183, .114, .003), (1.445, .157, .094, .008), (1.485, .092, .080, .012), (1.497, .072, .071, .012)]
CANVAS, BLUE, METAL, DARK = ("Gear canvas", (.110, .100, .070), .85), ("Gear blue", (.020, .060, .135), .7), ("Gear bronze", (.42, .25, .12), .35, .9), ("Gear strap", (.040, .036, .034), .8)


def start(name, mats):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    return Person(name, 1.0, .166, mats, {})


def follow_legs(body, ids):
    """The jacket's hem lifts with each thigh, so a raised leg stays under the cloth."""
    group = {b: body.vertex_groups[b] for b in ("hips", "thigh_L", "thigh_R")}
    for i in ids:
        co = body.data.vertices[i].co
        if co.z < .985:
            q = clamp((.985 - co.z) / .10)
            pull = q * q * (3 - 2 * q) * lerp(.80, .30, clamp((co.y + .06) / .14))
            left = clamp(.5 + co.x / .12)
            for g in body.vertex_groups:
                g.remove([i])
            for b, x in (("hips", 1 - pull), ("thigh_L", pull * left), ("thigh_R", pull * (1 - left))):
                if x > .01:
                    group[b].add([i], x, "REPLACE")


def save(p, file, ranks=0, hem=()):
    body, rig = p.rigged()
    if hem:
        follow_legs(body, hem)
    objects = [body, rig]
    if ranks:                                                                 # each rank bar becomes a mesh of its own
        for k in range(ranks):
            ids = {i for i, m in enumerate(body.data.materials) if m.name == f"Rank {k + 1}"}
            bpy.ops.object.select_all(action="DESELECT")
            bpy.context.view_layer.objects.active = body
            body.select_set(True)
            for x in (*body.data.vertices, *body.data.edges):
                x.select = False
            for f in body.data.polygons:
                f.select = f.material_index in ids
            before = set(bpy.data.objects)
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.separate(type="SELECTED")
            bpy.ops.object.mode_set(mode="OBJECT")
            bar = next(o for o in bpy.data.objects if o not in before)
            bar.name = bar.data.name = f"RankBar_{k + 1}"
            metal = bpy.data.materials["Field bronze"]
            for i in range(len(bar.data.materials)):
                bar.data.materials[i] = metal
            objects.append(bar)
    for o in objects:
        if o.type == "MESH":
            bpy.ops.object.select_all(action="DESELECT")
            bpy.context.view_layer.objects.active = o
            o.select_set(True)
            bpy.ops.object.material_slot_remove_unused()
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, file + ".glb"), export_format="GLB", use_selection=True, export_animations=False)
    print(f"FIELD {file}: {sum(len(f.vertices) - 2 for o in objects if o.type == 'MESH' for f in o.data.polygons)} triangles", flush=True)


def outfit():
    """Cropped wrap jacket with a yoke in the role's color, belt, cargo trousers with knee pads, short boots under strapped gaiters."""
    p = start("Field", {"skin": ("Skin", (.56, .315, .225), .6), "jacket": ("Field jacket", (.245, .195, .130), .82), "yoke": ("Field yoke", (.04, .085, .15), .8), "trousers": ("Field trousers", (.070, .068, .064), .85),
                        "shoes": ("Field boots", (.050, .030, .020), .6), "sole": ("Field soles", (.020, .019, .018), .7), "metal": ("Field bronze", (.42, .25, .12), .35, .9),
                        **{f"r{k}": (f"Rank {k + 1}", (.4, .25, .1)) for k in range(4)}})
    T = JACKET
    p.stack(T, "jacket", SKIRT, sides=32)
    band(p, T, .873, "jacket", SKIRT, .030, .005)
    p.bm.verts.index_update()
    hem = [v.index for v in p.bm.verts]
    ring = lambda z, g: [surf(T, z, 2 * math.pi * k / 40, g) for k in range(40)]
    p.loops([ring(z, g) for z, g in ((1.362, -.002), (1.364, .005), (1.40, .0055), (1.445, .0055), (1.480, .004), (1.486, -.002))], "yoke", ["chest", "spine"], cap=False)
    neckline(p, T, "yoke", .069, 1.516, .012)
    p.loops([ring(z, g) for z, g in ((1.020, .002), (1.021, .010), (1.058, .010), (1.059, .002))], "shoes", TRUNK, cap=False)          # belt
    p.sheet(lambda u, v, g: surf(T, lerp(1.013, 1.066, v), FRONT + math.radians(9) * (2 * u - 1), .009 + g), "metal", TRUNK, 6, 2, .006)
    lean = lambda z: FRONT + math.radians(lerp(-24, 26, clamp((z - .93) / .53)))                                                        # the wrap closes on a slant
    p.sheet(lambda u, v, g: surf(T, lerp(1.064, 1.358, v), lean(lerp(1.064, 1.358, v)) + math.radians(6) * (2 * u - 1), .001 + g), "jacket", TRUNK, 2, 10, .007)
    for z in (1.10, 1.18, 1.26, 1.33):
        p.blob(surf(T, z, lean(z), .009), (.0085, .0045, .0085), "metal", TRUNK, u=8, v=4)
    at = FRONT - math.radians(40)                                                                                                       # one chest pocket
    p.sheet(lambda u, v, g: surf(T, lerp(1.215, 1.310, v), at + math.radians(15) * (2 * u - 1), .001 + g), "jacket", TRUNK, 4, 2, .008)
    p.sheet(lambda u, v, g: surf(T, lerp(1.285, 1.322, v), at + math.radians(16.5) * (2 * u - 1), .007 + g), "jacket", TRUNK, 4, 1, .006)
    e = lambda x, z: surf(T, z, FRONT + math.asin(clamp(x / at_z(T, z)[1], -1, 1)), .0085)                                             # the ship's sign: an arc over a line
    p.wire([e(.046 + .017 * math.cos(q), 1.386 + .017 * math.sin(q)) for q in (math.pi * k / 12 for k in range(13))], .0024, "metal", ["chest"], sides=6)
    p.wire([e(.046 + x, 1.378) for x in (-.024, -.012, 0, .012, .024)], .0024, "metal", ["chest"], sides=6)
    p.arms("jacket", 1.05)
    for t, sx in (("L", 1), ("R", -1)):
        d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * .166, .005, 1.402))
        arm = [f"upper_arm_{t}", f"forearm_{t}"]
        p.tube(o, d, [(.110, .056, .053), (.111, .0605, .0570), (.150, .0592, .0562), (.151, .054, .051)], "yoke", arm, per=1)            # armband
        side = d.cross(Vector((0, 1, 0))).normalized() * (-1 if sx > 0 else 1)
        if side.x * sx < 0:
            side = -side
        patch = lambda lo, hi, wide, lift, ra, rb: (lambda u, v, g: o + d * lerp(lo, hi, v) + Vector((0, 1, 0)) * ((ra + lift + g) * math.sin(math.radians(wide) * (2 * u - 1))) + side * ((rb + lift + g) * math.cos(math.radians(wide) * (2 * u - 1))))
        for k in range(4):                                                                                                               # rank: bars on the outer cuff, as on the uniform
            lo = .478 - .015 * k
            p.sheet(patch(lo, lo + .008, 34, .001, lerp(.0515, .0445, clamp((lo - .35) / .11)), lerp(.0483, .0425, clamp((lo - .35) / .11))), f"r{k}", [f"forearm_{t}"], 8, 1, .004)
        leg = [f"thigh_{t}", f"shin_{t}"]
        L = [(.235, .050, .054, .010), (.262, .060, .064, .009), (.300, .069, .074, .006), (.40, .066, .071, .003), (.51, .067, .072, -.002), (.65, .079, .086, 0), (.80, .090, .101, .003), (.88, .083, .096, .005), (.94, .058, .070, .006)]
        p.stack(L, "trousers", leg, x=sx * .102, sides=20)
        on = lambda z, q, g: surf(L, z, q, g) + Vector((sx * .102, 0, 0))
        p.sheet(lambda u, v, g: on(lerp(.445, .575, v), FRONT + math.radians(58) * (2 * u - 1), .001 + g * (.35 + .65 * math.sin(math.pi * clamp(v, .04, .96)) ** .5)), "shoes", leg, 8, 5, .011)   # knee pad
        out_ = 0 if sx > 0 else math.pi                                                                                                 # thigh pocket on the outside
        p.sheet(lambda u, v, g: on(lerp(.635, .755, v), out_ + math.radians(36) * (2 * u - 1), .001 + g), "trousers", leg, 6, 1, .011)
        p.sheet(lambda u, v, g: on(lerp(.730, .768, v), out_ + math.radians(38) * (2 * u - 1), .011 + g), "trousers", leg, 6, 1, .006)
        foot = [f"shin_{t}", f"foot_{t}"]
        G = [(.092, .050, .066, .004), (.115, .052, .062, .008), (.17, .055, .061, .011), (.23, .061, .066, .010), (.268, .066, .070, .009), (.274, .060, .064, .009)]
        p.stack(G, "jacket", foot, x=sx * .108, sides=20)                                                                                  # gaiter
        for z in (.128, .250):
            loops = [[surf(G, z + h, 2 * math.pi * k / 20, g) + Vector((sx * .108, 0, 0)) for k in range(20)] for h, g in ((-.0075, -.002), (-.007, .0035), (.007, .0035), (.0075, -.002))]
            p.loops(loops, "shoes", foot, cap=False)
    p.stack([(.772, .040, .040, .004), (.80, .100, .072, .004), (.86, .170, .102, .003), (.93, .180, .124, .002), (1.0, .166, .122, .002)], "trousers", ["hips", "thigh_L", "thigh_R"], sides=28)
    p.shoes()
    save(p, "outfit", 4, hem)


# ---------------------------------------------------------------- gear: each piece rides on one bone
def solid(p, center, half, mat, soft=.02, rot=None, segments=2):
    """A box with rounded edges."""
    old = set(p.bm.verts)
    geo = bmesh.ops.create_cube(p.bm, size=2, matrix=Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*half, 1)))
    edges = {e for v in geo["verts"] for e in v.link_edges}
    bmesh.ops.bevel(p.bm, geom=list(edges), offset=soft, segments=segments, profile=.5, affect="EDGES")
    for f in {f for v in p.bm.verts if v not in old for f in v.link_faces}:
        f.material_index, f.smooth = p.slot[mat], True


def gear(p, name, bone):
    p.bm.verts.ensure_lookup_table()
    p.owners = [(list(p.bm.verts), [bone])]
    save(p, name)


def strap(p, pts, wide, mat="strap", per=2, thick=.005):
    """A flat strap whose broad side always faces away from the body."""
    pts = [Vector(q) for q in catmull([list(q) for q in pts], per)]
    loops = []
    for i, q in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        out = Vector((q.x * .55, q.y, max(q.z - 1.36, 0) * 2.2))
        out = (out - d * out.dot(d)).normalized()
        s = d.cross(out)
        loops.append([q + s * (wide * a) + out * (thick * b) for a, b in ((-1, -.6), (-1, .5), (-.8, 1), (.8, 1), (1, .5), (1, -.6))])
    p.loops(loops, mat, ["chest"])


def on_front(z, x, side=-1, lift=.014):
    """A point on the jacket this far from the middle; side -1 is the front, 1 the back."""
    return surf(JACKET, z, side * math.acos(clamp(x / at_z(JACKET, z)[1], -1, 1)), lift)


def ridge(x, y):
    """How high the jacket's shoulder is here."""
    lo, hi = 1.30, 1.497
    for _ in range(24):
        z = (lo + hi) / 2
        _, rx, ry, yc = at_z(JACKET, z)
        lo, hi = (z, hi) if (x / rx) ** 2 + ((y - yc) / ry) ** 2 < 1 else (lo, z)
    return lo


def pack():
    """Expedition pack: canvas bag, blue lid, a bedroll strapped under it."""
    p = start("Pack", dict(canvas=CANVAS, blue=BLUE, metal=METAL, strap=DARK))
    solid(p, Vector((0, .213, 1.235)), (.128, .070, .125), "canvas", .034)
    solid(p, Vector((0, .211, 1.362)), (.134, .077, .028), "blue", .024)
    solid(p, Vector((0, .294, 1.205)), (.088, .020, .070), "canvas", .016)                       # outer pocket
    solid(p, Vector((0, .300, 1.262)), (.092, .020, .018), "blue", .012)
    for sx in (-1, 1):
        solid(p, Vector((sx * .143, .215, 1.20)), (.022, .040, .068), "canvas", .015)            # side pockets
        p.wire([(sx * .062, y, z) for y, z in ((.290, 1.372), (.296, 1.330), (.324, 1.262), (.320, 1.200), (.300, 1.125), (.294, 1.098), (.262, 1.044), (.212, 1.030), (.170, 1.060), (.158, 1.100))], .010, "strap", ["chest"], flat=.35, lay=True)
        solid(p, Vector((sx * .062, .322, 1.250)), (.014, .005, .010), "metal", .003, segments=1)
    p.tube(Vector((-.165, .222, 1.066)), Vector((1, 0, 0)), [(0, .030, .030), (.006, .044, .044), (.324, .044, .044), (.330, .030, .030)], "blue", ["chest"], wide=Vector((0, 1, 0)), sides=20, per=1)
    bmesh.ops.translate(p.bm, vec=(0, -.018, .032), verts=list(p.bm.verts))                       # snug against the back, clear of the belt
    for sx in (-1, 1):
        path = [on_front(z, sx * x, 1, .016) for z, x in ((1.33, .070), (1.385, .080))]           # shoulder straps
        path += [Vector((sx * .090, y, ridge(.090, y) + .013)) for y in (.062, .036, .010, -.018, -.044)]
        path += [on_front(z, sx * x) for z, x in ((1.392, .094), (1.34, .104), (1.28, .114), (1.22, .128), (1.175, .148))]
        for q in (12, 28, 46, 64, 84):
            a = -math.radians(q) if q < 20 else math.radians(q - 20)
            path.append(surf(JACKET, 1.155, a if sx > 0 else math.pi - a, .014))
        strap(p, path, .017)
    gear(p, "pack", "chest")


def sling():
    """Tool roll slung across the back, for the one who does the repairs."""
    p = start("Sling", dict(canvas=CANVAS, blue=BLUE, metal=METAL, strap=DARK))
    a, b = Vector((-.150, .176, 1.115)), Vector((.105, .168, 1.385))
    d = (b - a).normalized()
    long = (b - a).length
    p.tube(a, d, [(0, .030, .030), (.006, .046, .046), (long - .006, .046, .046), (long, .030, .030)], "canvas", ["chest"], sides=20, per=1)
    for q in (.16, .5, .84):
        p.tube(a + d * (long * q - .012), d, [(0, .044, .044), (.001, .0495, .0495), (.023, .0495, .0495), (.024, .044, .044)], "blue" if q == .5 else "strap", ["chest"], sides=20, per=1)
    v = d.cross(Vector((0, 1, 0))).normalized()
    for i, (x, r, size) in enumerate(((-.020, .0075, .050), (.004, .0095, .036), (.024, .0065, .058))):          # handles sticking out of the roll
        o = b - d * .01 + v * x + Vector((0, (i - 1) * .010, 0))
        p.tube(o, d, [(0, r, r), (size * .6, r, r), (size * .9, r * 1.25, r * 1.25), (size, r * .7, r * .7)], "metal" if i != 1 else "blue", ["chest"], sides=10, per=1)
    path = [on_front(1.385, .098, 1, .012)] + [Vector((.098, y, ridge(.098, y) + .011)) for y in (.050, .022, -.006, -.034)]
    path += [on_front(z, x, -1, .013) for z, x in ((1.385, .090), (1.33, .052), (1.27, .006), (1.21, -.048), (1.155, -.108))]
    path += [surf(JACKET, z, q, .012) for z, q in ((1.122, -math.pi + .38), (1.108, math.pi), (1.105, math.pi - .40), (1.112, math.pi - .75), (1.118, math.pi - 1.05))]
    strap(p, path, .016, per=3)
    solid(p, on_front(1.27, .006, -1, .019), (.019, .005, .015), "metal", .004, Matrix.Rotation(math.radians(42), 4, "Y"), 1)
    gear(p, "sling", "chest")


def pouches():
    """Three pouches and a water bottle on the belt."""
    p = start("Pouches", dict(canvas=CANVAS, blue=BLUE, metal=METAL, strap=DARK))
    for deg, wide, tall, mat in ((-42, .036, .044, "canvas"), (-138, .036, .044, "canvas"), (62, .046, .038, "blue")):
        q = math.radians(deg)
        c = surf(JACKET, 1.012, q, .034)
        n = Vector((math.cos(q) / .184, math.sin(q) / .138, 0)).normalized()
        turn = Matrix.Rotation(math.atan2(n.y, n.x) + math.pi / 2, 4, "Z")
        solid(p, c, (wide, .023, tall), mat, .012, turn)
        solid(p, c + n * .004 + Vector((0, 0, tall * .62)), (wide + .003, .025, tall * .42), "blue" if mat == "canvas" else "canvas", .010, turn)
        solid(p, c + n * .029 + Vector((0, 0, tall * .26)), (.007, .004, .007), "metal", .003, turn, 1)
    q = math.radians(118)
    c = surf(JACKET, .970, q, .046)
    p.tube(c - Vector((0, 0, .070)), Vector((0, 0, 1)), [(0, .026, .026), (.006, .034, .034), (.110, .034, .034), (.126, .020, .020), (.130, .020, .020)], "metal", ["hips"], sides=18, per=1)
    p.tube(c + Vector((0, 0, .058)), Vector((0, 0, 1)), [(0, .023, .023), (.022, .023, .023), (.026, .017, .017)], "strap", ["hips"], sides=14, per=1)
    p.tube(c - Vector((0, 0, .018)), Vector((0, 0, 1)), [(0, .033, .033), (.001, .038, .038), (.040, .038, .038), (.041, .033, .033)], "strap", ["hips"], sides=18, per=1)
    gear(p, "pouches", "hips")


def lamp():
    """A lamp clipped to the shoulder, shining where its wearer faces."""
    p = start("Lamp", dict(blue=BLUE, metal=METAL, strap=DARK, glow=("Lamp glow", (1, .93, .78), .3)))
    m = p.mats["glow"].node_tree.nodes["Principled BSDF"]
    m.inputs["Emission Color"].default_value, m.inputs["Emission Strength"].default_value = (1, .88, .66, 1), 3.0
    base = on_front(1.372, -.100, -1, .012)
    solid(p, base, (.017, .007, .030), "strap", .005, Matrix.Rotation(math.radians(-14), 4, "X"), 2)
    c, f, w = base + Vector((0, .004, .008)), Vector((0, -1, -.06)).normalized(), Vector((1, 0, 0))
    p.tube(c, f, [(0, .012, .012), (.004, .0165, .0165), (.034, .0175, .0175), (.036, .021, .021), (.050, .0215, .0215), (.051, .017, .017), (.045, .016, .016)], "blue", ["chest"], wide=w, sides=20, per=1)
    p.tube(c + f * .037, f, [(0, .0175, .0175), (.0005, .0228, .0228), (.005, .0228, .0228), (.0055, .0175, .0175)], "metal", ["chest"], wide=w, sides=20, per=1)
    p.tube(c + f * .044, f, [(0, .0165, .0165), (.003, .0155, .0155), (.0055, .009, .009), (.006, .002, .002)], "glow", ["chest"], wide=w, sides=20, per=1)
    gear(p, "lamp", "chest")


def hat():
    """A soft field hat with a brim all round, sized for every head in the kit with its hair cropped."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "human_kit.glb"))
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    size = (rig.matrix_world @ rig.data.bones["neck"].head_local).z / 1.48
    heads = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(("Face_", "Hair_cropped_"))]
    pts = [np.array([o.matrix_world @ v.co for v in o.data.vertices]) for o in heads]
    faces = np.concatenate([q for o, q in zip(heads, pts) if o.name.startswith("Face_")])
    mid = Vector((0, float((faces[:, 1].min() + faces[:, 1].max()) / 2), float(faces[:, 2].max() - .115)))
    trees = [BVHTree.FromPolygons([Vector(v) for v in q], [tuple(f.vertices) for f in o.data.polygons]) for o, q in zip(heads, pts)]

    def reach(az, el):                                                        # az 0 is the front
        a, e = math.radians(az), math.radians(el)
        d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        return d, max((mid - (hit[0])).length for t in trees if (hit := t.ray_cast(mid + d * .6, -d))[0] is not None)
    n = 36
    els = list(range(0, 90, 6)) + [89.5]
    R = np.array([[reach(360 * k / n, e)[1] for k in range(n)] for e in els])
    for _ in range(3):                                                        # smooth, but never inside a head
        S = (np.roll(R, 1, 1) + 2 * R + np.roll(R, -1, 1)) / 4
        S[1:-1] = (S[:-2] + 2 * S[1:-1] + S[2:]) / 4
        R = np.maximum(R, S)

    def at(k, el, lift):
        d = reach(360 * k / n, el)[0]
        r = float(np.interp(el, els, R[:, k % n]))
        return (mid + d * (r + lift)) / size
    low = [18 + 7 * math.cos(2 * math.pi * k / n) for k in range(n)]
    flat = lambda k, out, drop: at(k, low[k] + 2, .012) + (Vector((at(k, low[k], 0).x, at(k, low[k], 0).y - mid.y / size, 0)).normalized() * out - Vector((0, 0, drop)))
    rings = [[at(k, low[k] + 8, .002) for k in range(n)], [at(k, low[k], .0035) for k in range(n)], [flat(k, .004, .010) for k in range(n)],
             [flat(k, .020, .018) for k in range(n)], [flat(k, .036, .030) for k in range(n)], [flat(k, .039, .028) for k in range(n)], [flat(k, .037, .024) for k in range(n)],
             [flat(k, .021, .011) for k in range(n)], [flat(k, .006, .000) for k in range(n)], [at(k, low[k] + 9, .014) for k in range(n)]]
    crown = [[at(k, min(low[k] + up, 89.4), lift) for k in range(n)] for up, lift in ((9, .014), (18, .016), (28, .018), (36, .018), (44, .015), (54, .011), (66, .008), (200, .007))]
    band_ = [[at(k, low[k] + up, lift) for k in range(n)] for up, lift in ((4.5, .006), (5, .0165), (13, .0185), (13.6, .010))]
    p = start("Hat", dict(canvas=("Hat canvas", (.245, .195, .130), .85), blue=BLUE))
    p.loops(rings + crown, "canvas", H, cap="end")
    p.loops(band_, "blue", H, cap=False)
    gear(p, "field_hat", "head")


for make in (outfit, pack, sling, pouches, lamp, hat):
    make()
print("FIELD OK")
