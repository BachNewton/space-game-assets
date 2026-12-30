"""Builds the cloth and gear of the Ombrey people kit: crew uniform with department colors and ranks, field outfit, five pieces of gear.

Run through the fleet queue:  run_blender.py build_people_parts.py
Writes people-kit/parts/*.glb. people_kit.py then joins them with the faces in people-kit/spec.json.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_character  # noqa: E402
import build_civilians  # noqa: E402
from build_character import JACKET  # noqa: E402
from build_civilians import BOOT_ROWS, FRONT, SKIN_ROW, band, collar, sheet  # noqa: E402
from ombrey import *  # noqa: E402,F403
from mathutils.bvhtree import BVHTree  # noqa: E402

PARTS = os.path.join(HERE, "people-kit", "parts")
DEPT = ("Department", (.50, .43, .31), 0, .8)
BRASS_ROW, LEATHER_ROW = ("Brass", (.76, .47, .17), 1, .3), ("Strap leather", (.085, .042, .022), 0, .6)
CANVAS_ROW = ("Field canvas", (.40, .29, .17), 0, .88)
# short belted jacket with room in it, and a shoulder cape that keeps grit and sun off
FIELD = [(.800, .222, .186, .002, 2.3), (.86, .220, .184, .001, 2.3), (.95, .208, .174, -.002, 2.35), (1.04, .188, .160, -.004, 2.4), (1.085, .182, .154, -.004, 2.4), (1.13, .188, .156, -.005, 2.4),
         (1.21, .198, .156, -.005, 2.4), (1.30, .200, .146, -.003, 2.4), (1.37, .196, .131, -.001, 2.4), (1.43, .197, .118, .004, 2.3), (1.482, .172, .098, .010, 2.2), (1.515, .100, .074, .014, 2.1), (1.535, .056, .056, .015, 2)]


class Light(Figure):
    """The same shapes with fewer segments along arms, legs and fingers: a person in the kit also carries a head and gear."""
    def stack(self, rows, mat, bones, x=0.0, sides=32, per=3, cap=True):
        super().stack(rows, mat, bones, x, min(sides, 40) if sides >= 40 else round(sides * .8), min(per, 2), cap)

    def tube(self, origin, direction, rows, mat, bones, wide=Vector((0, 1, 0)), sides=20, per=3, cap=True):
        super().tube(origin, direction, rows, mat, bones, wide, max(8, round(sides * .75)), min(per, 2), cap)


CAPE = [(1.325, .322, .180, 0, 2.1), (1.355, .310, .174, 0, 2.1), (1.40, .288, .162, .002, 2.1), (1.44, .260, .146, .005, 2.1), (1.48, .218, .122, .009, 2.1), (1.507, .160, .098, .013, 2.05), (1.527, .098, .076, .015, 2), (1.540, .064, .064, .015, 2)]


def follow(fig, layers):
    """Weights for cloth worn over other cloth: those of the layers under it, the nearer the stronger. layers: lists of (verts, bones)."""
    trees = []
    for owners in layers:
        weight = {v: Figure.weigh(v.co, bones) for verts, bones in owners for v in verts}
        index = {v: i for i, v in enumerate(weight)}
        polys = [[index[v] for v in f.verts] for f in fig.bm.faces if all(v in index for v in f.verts)]
        trees.append((BVHTree.FromPolygons([v.co.copy() for v in weight], polys), polys, [v.co.copy() for v in weight], list(weight.values())))

    def at(p):
        total = {}
        for tree, polys, points, weights in trees:
            q, _, f, d = tree.find_nearest(p)
            near = 1 / max(d, .004) ** 3
            share = [1 / max((points[i] - q).length, .001) for i in polys[f]]
            for i, s in zip(polys[f], share):
                for b, x in weights[i].items():
                    total[b] = total.get(b, 0) + near * x * s / sum(share)
        return total
    return at


def facing(rows, z, a, out):
    """A frame on the cloth: -Y points outward, Z up."""
    p = surf(rows, z, a, out)
    n = (surf(rows, z, a, out + .04) - p).normalized()
    up = (surf(rows, z + .02, a, out) - surf(rows, z - .02, a, out)).normalized()
    x = up.cross(-n).normalized() * -1
    return Matrix((x, -n, x.cross(-n))).transposed().to_4x4(), p


def tally(fig, rows, z, middle, out, mat, under, apart=.105):
    """Rank as a tally: one to three brass strokes on the left of the chest, the way the Houses count."""
    for i in range(3):
        fig.part = f"RankBar_{i + 1}"
        R, p = facing(rows, z, middle + (i - 1) * apart, out)
        w = under(p)                                              # each stroke moves as one stiff piece with the cloth at its middle
        fig.block(Matrix.Translation(p) @ R, (.0085, .009, .046), mat, lambda _, w=w: w, .002)
    fig.part = None


def save(name, fig, end=2):
    arm, pieces = fig.build(name, name + "_Rig")
    bpy.context.view_layer.update()
    export(os.path.join(PARTS, name + ".glb"), [arm, *pieces], end)
    print("BUILD OK", name, "triangles", tris(pieces))
    tree = BVHTree.FromPolygons([v.co for v in pieces[0].data.vertices], [tuple(p.vertices) for p in pieces[0].data.polygons])
    return tree


def uniform():
    fig = Light([material(*m) for m in (*build_character.PALETTE, DEPT)])
    build_character.body(fig)
    D = len(build_character.PALETTE)
    rings = []
    for h, g in ((.12, .002), (.14, .0085), (.86, .0100), (.88, .003)):      # department color on collar and cuffs
        rings.append([Vector(((.0535 + g) * math.cos(a), .015 + (.0545 + g) * math.sin(a), 1.512 + (.052 + .010 * math.sin(a)) * h)) for a in (math.radians(10 * k) for k in range(36))])
    fig.loops(rings, D, ["chest", "neck"], cap=False)
    for tag, sx in (("L", 1), ("R", -1)):
        d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        fig.tube(o, d, [(.500, .040, .035), (.502, .0478, .0425), (.548, .0472, .0412), (.550, .038, .032)], D, [f"forearm_{tag}"], per=1)
    tally(fig, JACKET, 1.355, FRONT + .62, .005, build_character.BRASS, lambda p: Figure.weigh(p, SKIRT))
    save("uniform", fig)


def civilians():
    """The three civilian outfits without their heads."""
    full = build_civilians.sheet
    build_civilians.sheet = lambda *a, n=20, **k: full(*a, n=max(6, round(n * .55)), **k)
    for name, spec in build_civilians.PEOPLE.items():
        fig = Light([material(*m) for m in spec["palette"]])
        spec["dress"](fig)
        save(name, fig)
    build_civilians.sheet = full


def field():
    fig = Light([material(*m) for m in (SKIN_ROW, CANVAS_ROW, ("Field cape", (.085, .010, .020), 0, .85), ("Field trousers", (.105, .080, .058), 0, .88), ("Field boots", (.060, .032, .019), 0, .6), LEATHER_ROW, BRASS_ROW, DEPT)])
    SKIN, CANVAS, CAPE_M, TROUSER, BOOT, LEATHER, BRASS, D = range(8)
    fig.stack(FIELD, CANVAS, SKIRT, sides=40, per=2)
    jacket, sleeves = [fig.owners[-1]], []
    band(fig, FIELD, .802, .826, .005, CANVAS, SKIRT)
    edge = lambda z: FRONT + .16 + .34 * (z - .80) / .70           # crossed over in front, right side outermost
    fig.loops([[surf(FIELD, z, edge(z) + a, g) for a, g in ((-.42, -.003), (-.30, .006), (0, .009), (.035, .007), (.04, -.003))] for z in (.803 + .56 * i / 18 for i in range(19))], CANVAS, SKIRT)
    band(fig, FIELD, 1.062, 1.106, .010, LEATHER, ["hips", "spine"])
    R, p = facing(FIELD, 1.084, FRONT, .012)
    fig.ring(p, Vector((0, -1, 0)), [(.013, -.004), (.027, -.004), (.027, .005), (.013, .005)], BRASS, ["hips", "spine"], sides=8, wide=Vector((1, 0, 0)))
    for s in (-1, 1):                                              # big flat pockets on the skirt of the jacket
        sheet(fig, FIELD, [.855 + .125 * i / 5 for i in range(6)], lambda z: .30, .012, CANVAS, SKIRT, middle=FRONT + s * .92, thick=.014, n=8)
        sheet(fig, FIELD, [.955 + .035 * i / 2 for i in range(3)], lambda z: .33, .017, LEATHER, SKIRT, middle=FRONT + s * .92, thick=.012, n=8)
    for tag, sx in (("L", 1), ("R", -1)):
        d, o = Vector((sx * ARM_DIR.x, 0, ARM_DIR.z)), Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        line = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
        fig.tube(o, d, [(-.05, .014, .012), (-.035, .032, .026), (-.005, .050, .042), (.06, .054, .049), (.15, .056, .053), (.25, .058, .056), (UPPER, .058, .056), (.37, .058, .054), (.42, .050, .047), (.44, .040, .038)], CANVAS, line, sides=18, per=2)
        sleeves.append(fig.owners[-1])
        fig.tube(o, d, [(.405, .040, .038), (.407, .055, .052), (.425, .056, .053), (.49, .049, .045), (.553, .046, .040), (.556, .034, .028)], LEATHER, line[2:], per=2)      # gauntlet over the sleeve
        for t in (.437, .515):
            fig.ring(o + d * t, d, [(.044, -.007), (.0575 - (t - .437) * .10, -.007), (.0575 - (t - .437) * .10, .007), (.044, .007)], BOOT, line[2:], 20, oval=.93)
        bare_hand(fig, tag, SKIN)
        x = sx * (HIP_X + .003)
        fig.stack([(.385, .062, .068, .006), (.41, .080, .086, .004), (.45, .088, .093, .001), (KNEE + .02, .086, .092, -.002), (.65, .092, .098, 0), (.80, .100, .108, .002), (.93, .084, .104, .002)], TROUSER, [f"thigh_{tag}", f"shin_{tag}"], x=x, sides=22, per=2)
        tall = [r for r in BOOT_ROWS if r[0] < .2] + [(.24, .060, .067, .010, 2), (.33, .067, .073, .006, 2), (.40, .070, .076, .004, 2), (.412, .070, .076, .004, 2)]
        fig.stack(tall, BOOT, [f"shin_{tag}", f"foot_{tag}"], x=sx * (HIP_X + .006), sides=24, per=2)
        fig.stack([(0, .054, .143, -.050, 2.6), (.022, .056, .146, -.050, 2.6), (.026, .050, .136, -.050, 2.6)], LEATHER, [f"foot_{tag}"], x=sx * (HIP_X + .006), sides=28, per=1)     # thick sole for rock
        for z in (.15, .365):
            _, rx, ry, yc, sq = row_at(tall, z)
            fig.loops([[ring_pt(rx + g, ry + g, yc, sq, 2 * math.pi * k / 28, zz) + Vector((sx * (HIP_X + .006), 0, 0)) for k in range(28)] for zz, g in ((z - .010, -.004), (z - .010, .005), (z + .010, .005), (z + .010, -.004))], LEATHER, [f"shin_{tag}", f"foot_{tag}"], cap=False)
    under = follow(fig, [jacket, sleeves])
    fine = smooth_rows(CAPE, 2)
    ring = lambda r, g: [ring_pt(r[1] + g, r[2] + g, r[3], r[4], 2 * math.pi * k / 44, r[0]) for k in range(44)]
    fig.loops([ring(r, 0) for r in fine] + [ring(r, -.007) for r in reversed(fine)], CAPE_M, under, wrap=True)
    hem = [r for r in fine if r[0] < 1.352]
    fig.loops([ring(r, .0035) for r in hem] + [ring(hem[-1], -.003), ring(hem[0], -.004)], D, under, wrap=True)
    collar(fig, CAPE_M, .046, .002)
    R, p = facing(CAPE, 1.497, FRONT, .004)                        # the octagon clasp again, as on the jacket
    n = -R.col[1].to_3d()
    for r, t0, t1 in ((.022, -.006, .006), (.015, .004, .0095)):
        fig.ring(p, n, [(.0005, t0), (r, t0), (r, t1 - .002), (r - .002, t1), (.0005, t1)], BRASS, ["chest"], sides=8, wide=Vector((1, 0, 0)))
    tally(fig, CAPE, 1.400, FRONT + .165, .006, BRASS, under, .066)      # between the pack straps, clear of the arm
    return save("field", fig)


def hit(tree, start, way):
    p, n, _, _ = tree.ray_cast(Vector(start), Vector(way).normalized())
    if p is None:
        sys.exit(f"PROBLEM no cloth under {start}")
    return p, n if n.dot(Vector(way)) < 0 else -n


def strap(fig, line, wide, thick, mat, bones):
    """A flat strap lying on the cloth. line: (point, outward) pairs."""
    loops = []
    for i, (p, n) in enumerate(line):
        t = (line[min(i + 1, len(line) - 1)][0] - line[max(i - 1, 0)][0]).normalized()
        n = (n - t * n.dot(t)).normalized()
        s = t.cross(n)
        loops.append([p + s * (wide * a) + n * (thick * b) for a, b in ((-1, -.5), (-1, .6), (-.8, 1), (.8, 1), (1, .6), (1, -.5))])
    fig.loops(loops, mat, bones)


def pack(tree):
    """A House strongbox on a carrying frame: goods and samples stay locked on the walk back."""
    fig = Figure([material(*m) for m in (("Strongbox", (.085, .010, .020), 0, .5), ("Cream panel", (.55, .47, .35), 0, .6), BRASS_ROW, LEATHER_ROW, CANVAS_ROW)])
    BOX, CREAM, BRASS, LEATHER, CANVAS = range(5)
    back = max(hit(tree, (x, .7, z), (0, -1, 0))[0].y for x in (-.1, 0, .1) for z in (1.14, 1.25, 1.36, 1.44))
    T = lambda x, y, z: Matrix.Translation((x, back + y, z))
    fig.block(T(0, .014, 1.29), (.24, .028, .33), LEATHER, ["chest"], .010)
    fig.block(T(0, .086, 1.29), (.310, .120, .340), BOX, ["chest"], .022)
    fig.block(T(0, .148, 1.29), (.215, .012, .235), CREAM, ["chest"], .005)
    for z in (1.185, 1.395):
        fig.block(T(0, .086, z), (.322, .132, .020), BRASS, ["chest"], .005)
    fig.ring(Vector((0, back + .154, 1.29)), Vector((0, 1, 0)), [(.0005, -.004), (.036, -.004), (.036, .006), (.028, .010), (.0005, .010)], BRASS, ["chest"], 8, wide=Vector((1, 0, 0)))      # octagon lock
    fig.tube(Vector((-.165, back + .080, 1.502)), Vector((1, 0, 0)), [(0, .030, .030), (.008, .041, .041), (.322, .041, .041), (.330, .030, .030)], CANVAS, ["chest"], sides=18, per=1)     # rolled ground cloth
    for x in (-.10, .10):
        fig.ring(Vector((x, back + .080, 1.502)), Vector((1, 0, 0)), [(.036, -.011), (.0445, -.011), (.0445, .011), (.036, .011)], LEATHER, ["chest"], 18)
    for s in (-1, 1):
        line = []
        for i in range(25):
            a = math.radians(-14 + (172 + 14) * i / 24)
            w = Vector((0, -math.cos(a), math.sin(a)))
            p, n = hit(tree, Vector((s * .098, 0, 1.30)) + w * .6, -w)
            line.append((p + n * .004, n))
        smooth = [((line[max(i - 1, 0)][0] + p * 2 + line[min(i + 1, 24)][0]) / 4, (line[max(i - 1, 0)][1] + n + line[min(i + 1, 24)][1]).normalized()) for i, (p, n) in enumerate(line)]
        smooth.append((Vector((s * .098, back + .012, smooth[-1][0].z - .03)), smooth[-1][1]))
        strap(fig, smooth, .019, .007, LEATHER, ["chest"])
        p, n = line[0]
        fig.block(Matrix.Translation(p + n * .008) @ n.to_track_quat("-Y", "Z").to_matrix().to_4x4(), (.048, .014, .028), BRASS, ["chest"], .003)
        side = []
        for i in range(11):                                        # lower strap, round the ribs to the foot of the box
            a = math.radians(-58 + 108 * i / 10) if s > 0 else math.radians(238 - 108 * i / 10)
            w = Vector((math.cos(a), math.sin(a), 0))
            z = p.z - .005 - (p.z - 1.15) * i / 10
            q, m = hit(tree, Vector((0, 0, z)) + w * .272, -w)
            side.append((q + m * .003, m))
        side[0] = (p + n * .004, n)
        strap(fig, side, .013, .006, LEATHER, ["chest"])
    save("strongbox_pack", fig)


def pouches(tree):
    fig = Figure([material(*m) for m in (LEATHER_ROW, ("Pouch flap", (.17, .085, .042), 0, .6), BRASS_ROW)])
    for deg, w, h, deep in ((-148, .080, .080, .042), (-34, .072, .074, .040), (-3, .060, .086, .038)):
        a = math.radians(deg)
        d = Vector((math.cos(a), math.sin(a), 0))
        p, n = hit(tree, Vector((0, 0, 1.058)) + d * .30, -d)
        n = Vector((n.x, n.y, 0)).normalized()
        M = Matrix.Translation(p + n * (deep / 2 + .004)) @ n.to_track_quat("-Y", "Z").to_matrix().to_4x4()
        fig.block(M, (w, deep, h), 0, ["hips"], .010)
        fig.block(M @ Matrix.Translation((0, -.004, h * .27)), (w + .007, deep + .004, h * .50), 1, ["hips"], .007)
        fig.ring(M @ Vector((0, -deep / 2 - .006, h * .08)), n, [(.0005, -.003), (.009, -.003), (.009, .003), (.0005, .005)], 2, ["hips"], 8)
    save("belt_pouches", fig)


def lamp(tree):
    fig = Figure([material(*m) for m in (BRASS_ROW, LEATHER_ROW, ("Lamp glass", (1, .82, .52), 0, .2, 4))])
    p, n = hit(tree, (.152, -.018, 1.9), (0, 0, -1))
    fig.block(Matrix.Translation(p + n * .004) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4(), (.052, .070, .012), 1, ["chest"], .004)
    c = p + Vector((.004, 0, .036))
    fig.tube(p, Vector((.1, 0, 1)), [(0, .009, .009), (.03, .009, .009)], 0, ["chest"], sides=10, per=1)
    fig.tube(c + Vector((0, .040, 0)), Vector((0, -1, 0)), [(0, .010, .010), (.006, .019, .019), (.050, .021, .021), (.058, .027, .027), (.078, .027, .027), (.079, .021, .021)], 0, ["chest"], sides=16, per=1, wide=Vector((1, 0, 0)))
    fig.tube(c + Vector((0, -.036, 0)), Vector((0, -1, 0)), [(0, .0215, .0215), (.006, .016, .016), (.008, .004, .004)], 2, ["chest"], sides=16, per=1, wide=Vector((1, 0, 0)))
    save("shoulder_lamp", fig)


def roll(tree):
    """The assayer's roll: files, touchstone and a folding balance, worn across the small of the back."""
    fig = Figure([material(*m) for m in (CANVAS_ROW, LEATHER_ROW, BRASS_ROW)])
    y = max(hit(tree, (x, .7, z), (0, -1, 0))[0].y for x in (-.12, 0, .12) for z in (.97, 1.0, 1.04, 1.08))
    c, r = Vector((0, y + .036, 1.012)), .036
    fig.tube(c + Vector((-.14, 0, 0)), Vector((1, 0, 0)), [(0, r * .7, r * .7), (.006, r, r), (.274, r, r), (.28, r * .7, r * .7)], 0, ["hips"], sides=20, per=1)
    for x in (-.075, .075):
        fig.ring(c + Vector((x, 0, 0)), Vector((1, 0, 0)), [(r - .003, -.012), (r + .004, -.012), (r + .004, .012), (r - .003, .012)], 1, ["hips"], 20)
        fig.block(Matrix.Translation(c + Vector((x, -.012, .046))), (.024, .012, .060), 1, ["hips"], .003)
        fig.block(Matrix.Translation(c + Vector((x, r + .004, 0))), (.030, .006, .020), 2, ["hips"], .002)
    save("assay_roll", fig)


def hat():
    """Flat-topped and square like the head under it, with a wide stiff brim."""
    fig = Figure([material(*m) for m in (CANVAS_ROW, DEPT, BRASS_ROW)])
    y, z0 = .010, 1.836
    top = [(z0, .101, .128, 3.0), (z0 + .05, .099, .125, 3.2), (1.940, .095, .120, 3.4), (1.954, .089, .113, 3.4), (1.960, .070, .092, 3.2), (1.961, .004, .004, 2)]
    ring = lambda rx, ry, sq, z, dip=0: [ring_pt(rx, ry, y, sq, 2 * math.pi * k / 48, z) - Vector((0, 0, dip * abs(math.cos(2 * math.pi * k / 48)) ** 2)) for k in range(48)]
    brim = [(.150, .178, 2.5, z0 - .002, -.002), (.196, .226, 2.4, z0 - .010, -.006), (.200, .230, 2.4, z0 - .015, -.006), (.194, .224, 2.4, z0 - .017, -.006), (.150, .178, 2.5, z0 - .010, -.002), (.0965, .1235, 3.4, z0 - .008, 0), (.0965, .1235, 3.4, z0 + .05, 0), (.091, .116, 3.6, 1.938, 0), (.070, .090, 3.4, 1.945, 0), (.004, .004, 2, 1.946, 0)]
    fig.loops([ring(rx, ry, sq, z) for z, rx, ry, sq in reversed(top)] + [ring(*b) for b in brim], 0, ["head"])
    fig.loops([ring(.101 + g, .128 + g, 3.0, z) for z, g in ((z0 + .002, -.004), (z0 + .002, .004), (z0 + .030, .0035), (z0 + .030, -.006))], 1, ["head"], cap=False)
    fig.block(Matrix.Translation((.104, y, z0 + .016)), (.007, .024, .024), 2, ["head"], .003)
    save("sun_hat", fig)


if __name__ == "__main__":
    os.makedirs(PARTS, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    uniform()
    civilians()
    cloth = field()
    pack(cloth)
    pouches(cloth)
    lamp(cloth)
    roll(cloth)
    hat()
