"""Modelling, rigging and export helpers shared by every build script in this folder. Blender only."""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
MINT = (.035, .80, .30)                           # the light both made peoples share
lerp = lambda a, b, u: a + (b - a) * u
MATS, SLOT = [], {}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    MATS.clear(), SLOT.clear()


def material(name, color, metallic=0.0, rough=.6, glow=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = metallic, rough
    if glow:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*color, 1), glow
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    SLOT[name] = len(MATS)
    MATS.append(m)
    return m


def catmull(rows, per):
    out = []
    ext = lambda k: rows[min(max(k, 0), len(rows) - 1)]
    for i in range(len(rows) - 1):
        for j in range(per):
            u = j / per
            out.append([.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
                        for a, b, c, d in zip(ext(i - 1), ext(i), ext(i + 1), ext(i + 2))])
    return out + [list(rows[-1])]


def at_z(rows, z):
    fine = catmull(rows, 12)
    z = min(max(z, fine[0][0]), fine[-1][0])
    for a, b in zip(fine, fine[1:]):
        if a[0] <= z <= b[0]:
            u = (z - a[0]) / max(b[0] - a[0], 1e-9)
            return [p + (q - p) * u for p, q in zip(a, b)]
    return fine[-1]


def se(c, n):
    return math.copysign(abs(c) ** (2 / n), c)


class Model:
    """Collects geometry, each piece with the bones that move it. `bones` is a list, or a function of a point giving weights."""

    def __init__(self, detail=1.0):
        self.detail = detail                     # scales how many sides round things get
        self.bm, self.owners, self.parts = bmesh.new(), [], {}

    def own(self, verts, bones, part=None):
        self.owners.append((verts, [bones] if isinstance(bones, str) else bones))
        if part:
            self.parts.setdefault(part, []).extend(verts)
        return verts

    def loops(self, loops, mat, bones, cap=True, closed=True, part=None):
        vs = [[self.bm.verts.new(p) for p in loop] for loop in loops]
        n = len(vs[0])
        for a, b in zip(vs, vs[1:]):
            for k in range(n if closed else n - 1):
                f = self.bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
                f.material_index, f.smooth = SLOT[mat], True
        if cap:
            for end in (vs[0], vs[-1]):
                f = self.bm.faces.new(end)
                f.material_index, f.smooth = SLOT[mat], True
        return self.own([v for loop in vs for v in loop], bones, part)

    def fit(self, sides):
        return max(8, 2 * round(sides * self.detail / 2))

    def stack(self, rows, mat, bones, x=0.0, sides=32, per=4, cap=True, n=2.0, part=None):
        """Horizontal sections: z, half width, half depth, y centre. n above 2 squares the corners."""
        sides = self.fit(sides)
        return self.loops([[Vector((x + rx * se(math.cos(2 * math.pi * k / sides), n), yc + ry * se(math.sin(2 * math.pi * k / sides), n), z))
                            for k in range(sides)] for z, rx, ry, yc in catmull(rows, per)], mat, bones, cap, part=part)

    def tube(self, origin, direction, rows, mat, bones, wide=None, sides=20, per=2, part=None, cap=True):
        """rows: distance, radius along `wide`, radius across it."""
        sides = self.fit(sides)
        origin, d = Vector(origin), Vector(direction).normalized()
        wide = Vector(wide) if wide is not None else (Y if abs(d.y) < .8 else X)
        wide = (wide - d * wide.dot(d)).normalized()
        v = d.cross(wide).normalized()
        return self.loops([[origin + d * t + wide * (a * math.cos(2 * math.pi * k / sides)) + v * (b * math.sin(2 * math.pi * k / sides))
                            for k in range(sides)] for t, a, b in catmull(rows, per)], mat, bones, cap, part=part)

    def puck(self, center, axis, radius, width, mat, bones, soft=.006, sides=28, part=None):
        """A cylinder with rounded rims, centred on a point."""
        w, r = width / 2, radius
        q = soft
        rows = [(-w, r - q), (-w + .3 * q, r - .3 * q), (-w + q, r), (w - q, r), (w - .3 * q, r - .3 * q), (w, r - q)]
        return self.tube(center, axis, [(t, a, a) for t, a in rows], mat, bones, sides=sides, per=1, part=part)

    def blob(self, center, size, mat, bones, rot=None, u=20, v=12, part=None):
        u, v = self.fit(u), max(6, round(v * self.detail))
        m = Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1))
        geo = bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=v, radius=1, matrix=m)
        for f in {f for w in geo["verts"] for f in w.link_faces}:
            f.material_index, f.smooth = SLOT[mat], True
        return self.own(geo["verts"], bones, part)

    def rbox(self, center, size, mat, bones, bevel=.015, rot=None, seg=2, part=None):
        before = set(self.bm.verts)
        m = Matrix.Translation(center) @ (rot or Matrix()) @ Matrix.Diagonal((*size, 1))
        geo = bmesh.ops.create_cube(self.bm, size=1, matrix=m)
        edges = list({e for v in geo["verts"] for e in v.link_edges})
        bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, segments=seg, affect="EDGES", profile=.6)
        new = [v for v in self.bm.verts if v not in before]
        for f in {f for v in new for f in v.link_faces}:
            f.material_index, f.smooth = SLOT[mat], True
        return self.own(new, bones, part)

    def ring(self, center, normal, radius, thick, mat, bones, squash=1.0, sides=28, part=None, rnd=8, tall=1.3):
        sides = self.fit(sides)
        n = Vector(normal).normalized()
        a = n.cross(Y).normalized() if abs(n.y) < .9 else X
        b = n.cross(a).normalized()
        loops = []
        for k in range(sides):
            t = 2 * math.pi * k / sides
            out = a * math.cos(t) + b * math.sin(t) * squash
            loops.append([Vector(center) + out * (radius + thick * math.cos(p)) + n * (thick * tall * math.sin(p))
                          for p in (2 * math.pi * j / rnd for j in range(rnd))])
        return self.loops(loops + [loops[0]], mat, bones, cap=False, part=part)

    def hose(self, path, radius, mat, bones, per=6, sides=10, part=None):
        """A round tube along a smooth path, with a steady frame so it doesn't twist."""
        sides = self.fit(sides)
        pts = [Vector(p) for p in catmull([list(q) for q in path], per)]
        loops, side = [], None
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            side = (side - t * side.dot(t)).normalized() if side else t.orthogonal().normalized()
            v = t.cross(side)
            loops.append([p + side * (radius * math.cos(a)) + v * (radius * math.sin(a)) for a in (2 * math.pi * k / sides for k in range(sides))])
        return self.loops(loops, mat, bones, part=part)

    def decal(self, on, center, half, mat, bones, grow=.002, dome=0.0, n=2.0, sides=32, rings=4, part=None, sink=.004):
        """A smooth patch lying on a surface. on(u, w, grow) gives the point; u and w are metres across and up."""
        sides = self.fit(sides)
        cu, cw = center
        grid = [[on(cu + half[0] * r * se(math.cos(a), n), cw + half[1] * r * se(math.sin(a), n), g)
                 for a in (2 * math.pi * k / sides for k in range(sides))]
                for r, g in [(.02, grow + dome)] + [(i / rings, grow + dome * (1 - (i / rings) ** 2)) for i in range(1, rings + 1)] + [(1.01, -sink)]]
        return self.loops(grid, mat, bones, part=part)

    # ------------------------------------------------------------ to a Blender object
    def mesh(self, name, groups=True, sharp=42, uv=True):
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.verts.index_update()
        me = bpy.data.meshes.new(name)
        self.where = [([v.index for v in vs], [v.co.copy() for v in vs], bones) for vs, bones in self.owners]
        self.partidx = {k: [v.index for v in vs] for k, vs in self.parts.items()}
        bm.to_mesh(me)
        bm.free()
        me.set_sharp_from_angle(angle=math.radians(sharp))
        for m in MATS:
            me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        if uv:
            select(ob)
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.003)
            bpy.ops.object.mode_set(mode="OBJECT")
        return ob

    def rig(self, name, BONES, rule=None):
        """Skins everything to an armature. rule(point, weights) may adjust the automatic weights of soft pieces."""
        ob = self.mesh(name)
        groups = {}

        def far(p, a, b):
            ab = b - a
            t = min(max((p - a).dot(ab) / ab.length_squared, 0), 1)
            return (p - (a + ab * t)).length

        for idx, cos, bones in self.where:
            for i, co in zip(idx, cos):
                if callable(bones):
                    w = bones(co)
                elif len(bones) == 1:
                    w = {bones[0]: 1}
                else:
                    w = {b: 1 / max(far(co, Vector(BONES[b][0]), Vector(BONES[b][1])), .004) ** 5 for b in bones}
                    if rule:
                        rule(co, w)
                top = sorted(w.items(), key=lambda q: -q[1])[:4]
                total = sum(q for _, q in top)
                for b, q in top:
                    if q / total > .01:
                        groups.setdefault(b, []).append((i, q / total))
        for b, items in groups.items():
            g = ob.vertex_groups.new(name=b)
            for i, q in items:
                g.add([i], q, "REPLACE")
        arm = bpy.data.objects.new(name + "Rig", bpy.data.armatures.new(name + "Rig"))
        bpy.context.collection.objects.link(arm)
        select(arm)
        bpy.ops.object.mode_set(mode="EDIT")
        for b, (h, t, parent) in BONES.items():
            eb = arm.data.edit_bones.new(b)
            eb.head, eb.tail = Vector(h), Vector(t)
            if parent:
                eb.parent = arm.data.edit_bones[parent]
        bpy.ops.object.mode_set(mode="OBJECT")
        ob.parent = arm
        ob.modifiers.new("Armature", "ARMATURE").object = arm
        pieces = [ob] + split(ob, self.partidx)
        for p in pieces:
            select(p)
            bpy.ops.object.material_slot_remove_unused()
        return arm, pieces


def split(ob, partidx):
    out = []
    for name, idx in partidx.items():
        g = ob.vertex_groups.new(name="part:" + name)
        g.add(idx, 1, "REPLACE")
    for name in partidx:
        select(ob)
        ob.vertex_groups.active_index = ob.vertex_groups["part:" + name].index
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.vertex_group_select()
        bpy.ops.mesh.separate(type="SELECTED")
        bpy.ops.object.mode_set(mode="OBJECT")
        piece = next(o for o in bpy.context.selected_objects if o != ob)
        piece.name = piece.data.name = name
        out.append(piece)
    for o in [ob] + out:
        for g in [g for g in o.vertex_groups if g.name.startswith("part:")]:
            o.vertex_groups.remove(g)
    return out


def select(*obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def node(name, loc, arm=None, bone=None, forward=(0, -1, 0), parent=None):
    """An empty whose -Y points along `forward`, on a bone or an object."""
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    e.empty_display_size = .05
    if arm:
        e.parent, e.parent_type, e.parent_bone = arm, "BONE", bone
    elif parent:
        e.parent = parent
    bpy.context.view_layer.update()
    f = Vector(forward)
    up = "Z" if abs(f.normalized().z) < .9 else "X"
    e.matrix_world = Matrix.Translation(loc) @ f.to_track_quat("-Y", up).to_matrix().to_4x4()
    return e


def capsule(name, radius, low, high, arm=None):
    b = bmesh.new()
    bmesh.ops.create_uvsphere(b, u_segments=12, v_segments=8, radius=radius)
    for v in b.verts:
        v.co.z += (high - radius) if v.co.z > 0 else (low + radius)
    m = bpy.data.meshes.new(name)
    b.to_mesh(m)
    b.free()
    o = bpy.data.objects.new(name, m)
    bpy.context.collection.objects.link(o)
    o.parent, o.hide_render, o.display_type = arm, True, "WIRE"
    return o


def cbox(name, size, loc, parent=None):
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1, matrix=Matrix.Translation(loc) @ Matrix.Diagonal((*size, 1)))
    m = bpy.data.meshes.new(name)
    b.to_mesh(m)
    b.free()
    o = bpy.data.objects.new(name, m)
    bpy.context.collection.objects.link(o)
    o.parent, o.hide_render, o.display_type = parent, True, "WIRE"
    return o


def track(ob, name):
    ad = ob.animation_data
    act, slot = ad.action, ad.action_slot
    t = ad.nla_tracks.new()
    t.name = name
    st = t.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None


def export(path, obs, anim=False):
    for o in obs:
        if o.animation_data:
            for t in o.animation_data.nla_tracks:
                t.mute = False
    select(*obs)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_animations=anim,
                              **(dict(export_animation_mode="NLA_TRACKS") if anim else {}))
    tris = sum(len(p.vertices) - 2 for o in obs if o.type == "MESH" and not o.name.startswith("Collision") for p in o.data.polygons)
    print("BUILD OK", os.path.basename(path), "triangles", tris, flush=True)
