"""Shared parts for the Open Horizon's interior scenes (engine room, medical bay): walls that follow the hull,
end walls with doorways, sliding doors, railings, the crew's chair, markers, crew props and fit checks.
Rooms are metres, forward -Y, port +X, origin on the floor at the centre."""
from marowen import *  # noqa: F403
from marowen_faces import LOOKS, express, give_head  # noqa: F401


class Room:
    """section: (height, half width) from floor to ceiling, just inside the hull. y0, y1: the end walls' inner faces."""

    def __init__(self, root, section, y0, y1):
        self.root, self.section, self.y0, self.y1 = root, section, y0, y1

    def half(self, z):
        s = self.section
        for (a, p), (b, q) in zip(s, s[1:]):
            if z <= b:
                return p + (q - p) * (max(z, a) - a) / (b - a)
        return s[-1][1]

    def side(self, s):
        """Surface over (y, height) on one flank, normal into the room."""
        def f(y, z):
            d = Vector((self.half(z + .02) - self.half(z - .02), 0, .04)).normalized()
            return Vector((s * self.half(z), y, z)), Vector((-s * d.z, 0, d.x))
        return f

    def wall(self, bm, y0, y1, z0, z1, t0, t1, mat, ny=1):
        """The same plate on both flanks, split where the section bends."""
        zs = [z0] + [z for z, _ in self.section if z0 + .01 < z < z1 - .01] + [z1]
        for s in (-1, 1):
            for a, b in zip(zs, zs[1:]):
                skin_patch(bm, self.side(s), y0, y1, a + (1e-4 if a == zs[0] else 0), b, ny, 1, t0, t1, mat)

    def rib(self, bm, y, w, deep, mat, line=None):
        """Frame running up one flank, over the ceiling and down the other."""
        top, tw = self.section[-1]
        self.wall(bm, y - w / 2, y + w / 2, 0, top, -.08, deep, mat)
        block(bm, -tw, tw, y - w / 2, y + w / 2, top - deep, top + .08, mat)
        if line is not None:
            self.wall(bm, y - w / 6, y + w / 6, .1, top - deep, deep - .01, deep + .02, line)
            block(bm, -tw, tw, y - w / 6, y + w / 6, top - deep - .02, top - deep, line)

    def end(self, bm, y, out, holes, mat, name=None):
        """End wall standing outward from y, with holes (x0, x1, z0, z1) and matching collision."""
        zs = sorted({z for z, _ in self.section} | {z for h in holes for z in h[2:]})
        ya, yb = sorted((y, y + out))
        number = 0
        for a, b in zip(zs, zs[1:]):
            cuts = sorted((h[0], h[1]) for h in holes if h[2] <= a and h[3] >= b)
            edges = [None] + [e for c in cuts for e in c] + [None]
            for left, right in zip(edges[::2], edges[1::2]):
                pts = [(-self.half(a) if left is None else left, a), (self.half(a) if right is None else right, a),
                       (self.half(b) if right is None else right, b), (-self.half(b) if left is None else left, b)]
                loft(bm, [[Vector((x, q, z)) for x, z in pts] for q in (ya, yb)], lambda i, k: mat)
                if name:
                    number += 1
                    convex(f"Collision_{name}_{number}", self.root, [Vector((x, q, z)) for x, z in pts for q in (ya, yb)])

    def doorway(self, name, y, out, z, clear=1.4, tall=2.2, x=0.0):
        """Two sliding leaves inside the wall, with a marigold frame. Returns [(leaf, slide)]."""
        bm = bmesh.new()
        a, b = sorted((y - out * .30, y + out * 1.1))
        for s in (-1, 1):
            block(bm, x + s * clear / 2, x + s * (clear / 2 + .13), a, b, z, z + tall + .13, GOLD)
        block(bm, x - clear / 2, x + clear / 2, a, b, z + tall, z + tall + .13, GOLD)
        block(bm, x - clear / 2, x + clear / 2, a, b, z - .03, z + .008, SHELL)
        finish(bm, f"DoorFrame_{name}", self.root, .008)
        leaves = []
        for s, side in ((1, "Port"), (-1, "Starboard")):
            bm = bmesh.new()
            w = clear / 2
            block(bm, 0, s * (w + .01), -.03, .03, 0, tall, WHITE)
            block(bm, s * .08, s * (w - .08), -.04, .04, .12, 1.0, TAN)
            block(bm, s * .16, s * (w - .14), -.042, .042, 1.28, 1.92, CABIN)
            ob = finish(bm, f"Door_{name}_{side}", self.root, .006, (x, y + out / 2, z + .012))
            collision(f"Collision_Door_{name}_{side}", ob, 0, s * w, -.045, .045, 0, tall)
            clip(ob, "Door_Open", "location", 0, [(0, x), (.9, x + s * w)])
            leaves.append(ob)
        return leaves

    def solid_sides(self, step=5.0):
        """Collision for floor, flanks and ceiling."""
        s = self.section
        collision("Collision_Floor", self.root, -s[0][1], s[0][1], self.y0 - .3, self.y1 + .3, -.2, 0)
        collision("Collision_Ceiling", self.root, -s[-1][1], s[-1][1], self.y0, self.y1, s[-1][0], s[-1][0] + .2)
        for i, ((a, p), (b, q)) in enumerate(zip(s, s[1:]), 1):
            for t, side in ((1, "Port"), (-1, "Starboard")):
                convex(f"Collision_Wall_{side}_{i}", self.root, [Vector((t * (w + e), y, z)) for z, w in ((a, p), (b, q)) for e in (0, .25) for y in (self.y0, self.y1)])


def railing(bm, line, high=1.05, step=1.3):
    """Marigold hand rail, middle rail and toe board over a polyline of floor points."""
    line = [Vector(p) for p in line]
    up = Vector((0, 0, 1))
    for a, b in zip(line, line[1:]):
        rod(bm, a + up * high, b + up * high, .024, GOLD, 8)
        rod(bm, a + up * high * .52, b + up * high * .52, .014, SHELL, 6)
        beam(bm, a + up * .06, b + up * .06, .02, .11, WHITE)
        n = max(int(round((b - a).length / step)), 1)
        for i in range(n + 1):
            rod(bm, a.lerp(b, i / n), a.lerp(b, i / n) + up * high, .017, SHELL, 6)


def rail_collision(root, name, line, high=1.1):
    line = [Vector(p) for p in line]
    for i, (a, b) in enumerate(zip(line, line[1:]), 1):
        d = (b - a).normalized()
        n = Vector((-d.y, d.x, 0)).normalized() * .03
        convex(f"Collision_{name}_{i}", root, [p + n * s + Vector((0, 0, z)) for p in (a, b) for s in (-1, 1) for z in (0, high)])


def pipe(bm, line, r, mat, bands=None, sides=10):
    """Pipe with ball corners, and a flange at both ends of each straight."""
    line = [Vector(p) for p in line]
    for a, b in zip(line, line[1:]):
        rod(bm, a, b, r, mat, sides)
        if bands is not None and (b - a).length > .5:
            u = (b - a).normalized()
            for p, d in ((a, u), (b, -u)):
                rod(bm, p + d * .12, p + d * .19, r * 1.35, bands, sides)
    for p in line[1:-1]:
        blob_ = bmesh.ops.create_uvsphere(bm, u_segments=sides, v_segments=6, radius=r * 1.02, matrix=T(p))
        for f in {f for v in blob_["verts"] for f in v.link_faces}:
            f.material_index = mat


def square(half, z, soft=.30, per=4, center=(0, 0)):
    """Rounded square like the field coils in the ship's deck, lying flat at height z."""
    q = [Vector((center[0] + a * half, center[1] + b * half, z)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    out = []
    for k in range(4):
        p, a, b = q[k], q[k - 1], q[(k + 1) % 4]
        for e in range(per + 1):
            u = e / per
            out.append(p.lerp(a, soft) * (1 - u) ** 2 + p * 2 * u * (1 - u) + p.lerp(b, soft) * u * u)
    return out


def coil(bm, profile, mats, m=None, **kw):
    """Closed ring of rounded squares. profile: (half size, height), in order round the section."""
    m = m or Matrix()
    vs = [[bm.verts.new(m @ p) for p in square(h, z, **kw)] for h, z in profile]
    n, faces = len(vs[0]), []
    for i in range(len(vs)):
        j = (i + 1) % len(vs)
        for k in range(n):
            f = bm.faces.new((vs[i][k], vs[i][(k + 1) % n], vs[j][(k + 1) % n], vs[j][k]))
            f.material_index = mats[i]
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def chair(root, name="Seat"):
    """The crew's chair: seat at 0.42 m, facing -Y."""
    bm = bmesh.new()
    turned(bm, (0, 0, .03), (0, 0, .36), ((0, .24), (.06, .24), (.14, .07), (.85, .055), (1, .13)), SHELL, 24)
    pad = lambda z, k: [Vector((x * k, y * k, z)) for x, y in ((.19, -.25), (.245, -.18), (.25, .16), (.20, .23), (-.20, .23), (-.25, .16), (-.245, -.18), (-.19, -.25))]
    loft(bm, [pad(z, k) for z, k in ((.345, .86), (.36, .98), (.40, 1.0), (.418, .94))], lambda i, k: TAN)
    back = []
    for i in range(9):                                               # curved shell back
        z = .44 + .60 * i / 8
        w = .235 - .05 * (i / 8) ** 2 - (.02 if i == 0 else 0)
        y = .225 + .09 * i / 8
        front = [Vector((w * u, y - .045 * u * u, z)) for u in (-1, -.6, -.2, .2, .6, 1)]
        back.append(front + [p + Vector((0, .05, 0)) for p in reversed(front)])
    loft(bm, back, lambda i, k: TAN if k < 5 else WHITE)
    beam(bm, (0, .16, .36), (0, .27, .52), .14, .035, SHELL)
    for s in (-1, 1):
        rod(bm, (s * .25, .12, .38), (s * .285, .10, .60), .014, SHELL, 10)
        capsule(bm, (s * .285, .14, .615), (s * .285, -.13, .615), .024, WHITE, 12)
    return soften(finish(bm, name, root, .004), 40)


def seat_at(root, number, m, first=None):
    """A chair with its Seat marker and collision. Later chairs share the first one's mesh."""
    if first is None:
        ob = chair(root)
    else:
        ob = link(bpy.data.objects.new("Seat", first.data), root)
        for mod in first.modifiers:
            new = ob.modifiers.new(mod.name, mod.type)
            for a in ("width", "segments", "limit_method", "split_angle"):
                if hasattr(mod, a):
                    setattr(new, a, getattr(mod, a))
    ob.name = f"Chair_{number:02d}"
    ob.matrix_local = m
    empty(f"Seat_{number:02d}", root, m.translation, m, .4)
    collision(f"Collision_Chair_{number:02d}", root, -.28, .28, -.26, .34, 0, 1.05, m)
    return ob


def marker(name, root, at, facing):
    """Place to stand: origin on the floor, -Y toward what it faces."""
    return aim_marker(name, root, at, facing, .4)


# ---------------------------------------------------------------- crew props for the renders and fit checks, never exported
class Crew:
    def __init__(self):
        self.all = []

    def add(self, m, turns, low=0.0):
        if not self.all:
            import build_character
            rig, body, _ = build_character.make("Crew")
            rig.animation_data_clear()
        else:                                                        # the same uniform and skeleton, another person
            rig, body = (link(o.copy(), None) for o in self.all[0])
            body.parent = rig
            next(x for x in body.modifiers if x.type == "ARMATURE").object = rig
            rig.matrix_world = Matrix()
            pose_rig(rig, {})
            bpy.context.view_layer.update()
            give_head(rig, body, *LOOKS[len(self.all) % len(LOOKS)])
        pose_rig(rig, turns, (0, 0, -low))
        rig.matrix_world = m
        self.all.append((rig, body))
        bpy.context.view_layer.update()
        return rig

    def check(self, root, skip=()):
        """How deep each person sits or stands inside the room's visible parts."""
        room, _ = solid([o for o in root.children_recursive if not o.name.startswith(tuple(skip) or ("-",))])
        for i, (rig, body) in enumerate(self.all, 1):
            worst, where = 0.0, None
            for q in list(solid([body])[1])[::3]:
                at_, nn, _, dist = room.find_nearest(q)
                if at_ is not None and (q - at_).dot(nn) < 0 and dist < .10 and dist > worst:
                    worst, where = dist, q
            print(f"CHECK person {i}: deepest contact with the room {worst * 1000:.0f} mm", tuple(round(v, 2) for v in where) if where else "")

    def hide(self, i):
        for o in self.all[i][0].children_recursive:
            o.hide_render = True

    def clear(self):
        for rig, body in self.all:
            for o in [*rig.children_recursive, rig]:
                bpy.data.objects.remove(o)


def walk_check(root, paths, held=("Door_Open",), wide=.30, tall=1.80):
    """Pushes a person-sized box along each path (name -> floor points) against everything, collision included."""
    from mathutils.bvhtree import BVHTree
    pose(*held)
    shapes = []
    for ob in root.children_recursive:
        if ob.type == "MESH" and not ob.name.startswith("Trigger"):
            deps = bpy.context.evaluated_depsgraph_get()
            me = ob.evaluated_get(deps).to_mesh()
            shapes.append((ob.name, BVHTree.FromPolygons([ob.matrix_world @ v.co for v in me.vertices], [list(p.vertices) for p in me.polygons])))
    for name, pts in paths.items():
        hits = {}
        pts = [Vector(p) for p in pts]
        for a, b in zip(pts, pts[1:]):
            n = max(int((b - a).length / .1), 1)
            for i in range(n + 1):
                p = a.lerp(b, i / n)
                bm = bmesh.new()
                lift = .45 if abs(a.z - b.z) > .1 else .06               # over the steps on a stair
                box(bm, T(p + Vector((0, 0, (tall + lift) / 2))), (wide * 2, wide * 2, tall - lift), 0)
                t = BVHTree.FromBMesh(bm)
                bm.free()
                for label, tree_ in shapes:
                    if t.overlap(tree_):
                        hits.setdefault(label, tuple(round(v, 2) for v in p))
        print(f"CHECK path {name}:", hits or "clear")
    pose()
