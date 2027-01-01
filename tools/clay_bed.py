"""The bed of fired clay pebbles that plants on a ship are grown in: one sheet with the picture "pebbles" of materials.py, and single stones only where one sees them
from the side, at the front edge, and dark wet ones at the foot of each plant. Every plant stands in a hollow.

    import clay_bed
    clay_bed.bed(bm, frame, 4.5, .43, [(x, y), ...], sheet=PEBBLES, clay=CLAY, wet=WET, seed=3)
    z = clay_bed.height(x, y, hollows)          how high the bed is at a place: a plant's origin belongs there

frame: a matrix from the bed's own axes, in meters: X along it from 0, Y from the back at 0 to the front edge, Z up from its level. sheet, clay, wet: material numbers.
"""
import math
import random

DEEP, WIDE = .021, .058                          # a hollow
SIZES = (.0112, .2), (.0076, .45), (.0050, 1.0)  # radius, and the share of stones up to this size


def height(x, y, hollows):
    z = .0025 * math.sin(x * 9.1 + 1.3 * math.sin(y * 11)) + .0020 * math.sin(x * 23 + y * 17)
    for u, v in hollows:
        r = math.hypot(x - u, y - v) / WIDE
        z += .004 * math.exp(-(r - 1.7) ** 2 * 3) - DEEP * math.exp(-r ** 2.6 * .8)
    return z


def bed(bm, frame, w, d, hollows, sheet, clay, wet, seed=0, step=.021, edge=.019, foot=17):
    """Returns how many single stones it made; each has 80 triangles."""
    import bmesh
    from mathutils import Matrix, Vector
    rng = random.Random(seed)
    nx, ny = round(w / step), round(d / step)
    rows = [[bm.verts.new(frame @ Vector((w * i / nx, d * j / ny, height(w * i / nx, d * j / ny, hollows)))) for i in range(nx + 1)] for j in range(ny + 1)]
    for a, b in zip(rows, rows[1:]):
        for i in range(nx):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i])).material_index = sheet

    def stone(x, y, r, mat, sink=.25):
        q = [Vector([rng.gauss(0, 1) for _ in range(3)]).normalized() for _ in range(3)]
        z = height(x, y, hollows) + r * (1 - 2 * sink) * .8
        m = frame @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(rng.uniform(0, 6.3), 4, "Z") @ Matrix.Rotation(rng.uniform(-.4, .4), 4, "X")
        vs = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)["verts"]
        long_, flat = rng.uniform(1, 1.25), rng.uniform(.72, .92)
        for v in vs:                             # never quite round
            k = r * (1 + .10 * math.sin(2.2 * v.co.dot(q[0]) + 1) + .07 * math.sin(3.1 * v.co.dot(q[1])) + .05 * v.co.dot(q[2]))
            v.co = m @ Vector((v.co.x * k * long_, v.co.y * k, v.co.z * k * flat))
        for f in {f for v in vs for f in v.link_faces}:
            f.material_index = mat

    def size():
        p = rng.random()
        return next(r for r, share in SIZES if p <= share) * rng.uniform(.88, 1.12)
    n, x = 0, .012
    while x < w - .012:                          # along the front edge
        r = size()
        stone(x, d - r - rng.uniform(.001, .007), r, clay)
        if rng.random() < .55:
            q = size()
            stone(x + rng.uniform(-.008, .008), d - 2 * r - q - rng.uniform(.004, .016), q, clay, .38)
            n += 1
        x += r + edge * rng.uniform(.35, .75)
        n += 1
    for u, v in hollows:                         # where water has just been
        for k in range(foot):
            a, far = k * 2.4 + rng.uniform(-.3, .3), .016 + .044 * math.sqrt((k + .5) / foot)
            if .012 < v + far * math.sin(a) < d - .012:
                stone(u + far * math.cos(a), v + far * math.sin(a), size(), wet, .20)
                n += 1
    return n
