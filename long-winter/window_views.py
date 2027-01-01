"""What one sees through the windows of the Long Winter from outside: the front of every room, furnished and lit by its own lamps, painted into one picture (window_views.jpg).

build_hull.py calls make(). With the word bake it lights them anew; without it, it takes the picture that lies beside this script.
Each room's front is a part of its own, View_Room_<name> or View_Ward_<nn>: a game hides it when the room itself is loaded.
"""
import os
import random

import form
import numpy as np
from form import *  # noqa: F403
from form import bmesh, bpy, math

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE = 4096
V = Vector  # noqa: F405
rnd = random.Random(5)


def cloth_that_glows(name, color):
    """For curtains: the lamp behind them shines through."""
    i = form.add(name, color, 0, .9)
    nt = form.MATS[i].node_tree
    t, d, a, o = nt.nodes.new("ShaderNodeBsdfTranslucent"), nt.nodes.new("ShaderNodeBsdfDiffuse"), nt.nodes.new("ShaderNodeMixShader"), nt.nodes["Material Output"]
    t.inputs[0].default_value = d.inputs[0].default_value = (*color, 1)
    a.inputs[0].default_value = .6
    nt.links.new(t.outputs[0], a.inputs[1]), nt.links.new(d.outputs[0], a.inputs[2]), nt.links.new(a.outputs[0], o.inputs[0])
    form.MATS[i].use_backface_culling = False
    return i


class Views:
    def __init__(self, h):
        self.h, self.parts, self.shine, self.lamps = h, {}, {}, []
        self.curtain = [cloth_that_glows("Curtain red", (.62, .16, .11)), cloth_that_glows("Curtain cream", (.78, .66, .48)), cloth_that_glows("Curtain grey", (.45, .44, .42))]
        self.green = form.add("Leaves", (.10, .19, .055), 0, .6)
        self.warm = form.add("Painted wall", (.56, .49, .41), 0, .8)
        m = form.MATS
        m.append(form.material("Drawings", (.8, .8, .8), 0, .9))
        self.paper = len(m) - 1
        nt, b = m[-1].node_tree, m[-1].node_tree.nodes["Principled BSDF"]
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(f"{HERE}/drawings.jpg", check_existing=True)
        nt.links.new(t.outputs[0], b.inputs["Base Color"]), nt.links.new(t.outputs[0], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = .55

    def of(self, who):
        self.who = who
        self.bm, self.sh = self.parts.setdefault(who, bmesh.new()), self.shine.setdefault(who, bmesh.new())
        return self.bm

    # ---- light
    def light(self, at, watts, color=(1, .64, .34), size=.08):
        self.lamps.append((V(at), watts, color, size))

    def pendant(self, x, y, z, top, watts, color=(1, .64, .34), r=.20):
        """A lamp on a cord over a table."""
        tube(self.bm, (x, y, z + .2), (x, y, top), .012, DARK, 5)
        lathe(self.bm, Matrix.Translation((x, y, z)), [(0, r), (.10, r * .9), (.22, .03)], [CORAL, CORAL], (None, CORAL), 12)
        lathe(self.bm, Matrix.Translation((x, y, z)), [(.10, r * .85), (.0, r * .96)], [CREAM], (None, None), 12)
        lathe(self.sh, Matrix.Translation((x, y, z - .03)), [(-.05, .02), (0, .07), (.07, .05)], [LAMP, LAMP], (LAMP, LAMP), 10)
        self.light((x, y, z - .12), watts, color)

    def bulb(self, x, y, z, watts, r=.06, color=(1, .64, .34)):
        lathe(self.bm, Matrix.Translation((x, y, z)), [(0, r * 1.5), (.03, r * 1.4)], [FRAME], (FRAME, FRAME), 10)
        lathe(self.sh, Matrix.Translation((x, y, z + .03)), [(0, r * .9), (r * 1.4, r), (r * 2.4, r * .3)], [LAMP, LAMP], (LAMP, LAMP), 10)
        self.light((x, y, z + .03 + r * 3.2), watts, color)

    # ---- things
    def table(self, x, y, z, w, d, h=.74):
        rbox(self.bm, (x, y, z + h - .05), (w, d, .05), WOOD)
        for a in (-1, 1):
            for b in (-1, 1):
                rbox(self.bm, (x + a * (w / 2 - .1), y + b * (d / 2 - .1), z), (.08, .08, h - .05), WOOD)
        for _ in range(int(w * 2)):
            a, b = x + rnd.uniform(-w, w) * .42, y + rnd.uniform(-d, d) * .36
            lathe(self.bm, Matrix.Translation((a, b, z + h)), [(0, .035), (.09, .042)], [rnd.choice((CREAM, CORAL, STONE))], (None, DARK), 8)

    def bench(self, x, y, z, w, d=.36):
        rbox(self.bm, (x, y, z + .40), (w, d, .05), WOOD)
        rbox(self.bm, (x, y, z + .45), (w - .06, d - .04, .04), rnd.choice((FELT, WOOL)))
        for a in (-1, 1):
            rbox(self.bm, (x + a * (w / 2 - .14), y, z), (.07, d - .06, .40), FRAME)

    def bunk(self, x, y, z, levels=1, along="y", quilt=None):
        w, l = (.95, 1.95) if along == "y" else (1.95, .95)
        for k in range(levels):
            q = z + .38 + k * 1.15
            rbox(self.bm, (x, y, q - .10), (w, l, .10), WOOD)
            rbox(self.bm, (x, y, q), (w - .06, l - .06, .14), LINEN, soft=.05)
            a, b = (x, y + .3) if along == "y" else (x + .3, y)
            rbox(self.bm, (a, b, q + .10), ((w, l * .68, .09) if along == "y" else (w * .68, l, .09)), quilt or rnd.choice((WOOL, FELT, CREAM)), soft=.04)
            a, b = (x, y - l / 2 + .28) if along == "y" else (x - w / 2 + .28, y)
            rbox(self.bm, (a, b, q + .13), ((.62, .36, .12) if along == "y" else (.36, .62, .12)), CREAM, soft=.05)
        if levels > 1:
            for a in (-1, 1):
                for b in (-1, 1):
                    rbox(self.bm, (x + a * (w / 2 - .03), y + b * (l / 2 - .03), z), (.07, .07, .5 + levels * 1.1), WOOD)

    def chair(self, x, y, z, turn=0, mat=FELT):
        m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
        rbox(self.bm, (0, 0, .42), (.52, .50, .08), mat, m=m)
        rbox(self.bm, (0, .25, .48), (.50, .08, .66), mat, m=m)
        rbox(self.bm, (0, 0, 0), (.10, .10, .42), FRAME, m=m)
        rbox(self.bm, (0, 0, 0), (.50, .50, .05), FRAME, m=m)

    def shelf(self, x, y, z, w, levels=3, green=False):
        for k in range(levels):
            q = z + .5 + k * .46
            rbox(self.bm, (x, y, q), (w, .28, .03), WOOD)
            a = x - w / 2 + .05
            while a < x + w / 2 - .15:
                if green:
                    self.pot(a + .08, y, q + .03)
                    a += .30
                else:
                    t, hi = rnd.uniform(.03, .07), rnd.uniform(.18, .30)
                    rbox(self.bm, (a, y, q + .03), (t, .2, hi), rnd.choice((CORAL, SLATE, CREAM, LEATHER, FELT, WOOD)), soft=.005)
                    a += t + (.16 if rnd.random() < .12 else .006)
            if green:
                rbox(self.sh, (x, y, q + .40), (w - .1, .04, .02), WORK, soft=0)
                self.light((x, y - .05, q + .36), 3.5, (1, .9, .78), .3)
        for s in (-1, 1):
            rbox(self.bm, (x + s * w / 2, y, z), (.04, .3, .5 + levels * .46), WOOD)

    def pot(self, x, y, z, k=1.0):
        lathe(self.bm, Matrix.Translation((x, y, z)), [(0, .05 * k), (.10 * k, .07 * k)], [STONE], (None, DARK), 8)
        for i in range(9):
            a, r, hi = rnd.uniform(0, 6.3), rnd.uniform(.05, .13) * k, rnd.uniform(.08, .24) * k
            c, t = V((x, y, z + .09 * k)), V((math.cos(a), math.sin(a), 0))
            n = V((-t.y, t.x, 0)) * .035 * k
            q = [c, c + t * r * .6 + n + V((0, 0, hi * .8)), c + t * r + V((0, 0, hi)), c + t * r * .6 - n + V((0, 0, hi * .8))]
            for f in (q, q[::-1]):
                self.bm.faces.new([self.bm.verts.new(p) for p in f]).material_index = self.green

    def stove(self, x, y, z, top, k=1.0, watts=14):
        m = Matrix.Translation((x, y, z))
        lathe(self.bm, m, [(0, .44 * k), (.1, .44 * k), (.12, .38 * k), (.95 * k, .38 * k), (1.0 * k, .44 * k), (1.06 * k, .10), (top - z, .10)], [STONE, STONE, FRAME, STONE, FRAME, FRAME], (None, FRAME), 6)
        rbox(self.sh, (x, y - .36 * k, z + .32), (.30 * k, .06, .30 * k), EMBER, soft=.01)
        self.light((x, y - .55 * k, z + .45), watts, (1, .36, .10), .15)

    def drape(self, x0, x1, z0, z1, front, mat, at=.14, fold=.11):
        """A curtain behind the glass, from x0 to x1, gathered in folds. front(x, z) is where the glass is."""
        n, m = max(6, int((x1 - x0) / fold * 6)), 7
        g = [[self.bm.verts.new((x0 + (x1 - x0) * i / n, front(x0 + (x1 - x0) * i / n, z0 + (z1 - z0) * j / m) + at + .045 * math.sin(math.tau * i / 6 + .4 * math.sin(j * .7)), z0 + (z1 - z0) * j / m)) for j in range(m + 1)] for i in range(n + 1)]
        for i in range(n):
            for j in range(m):
                self.bm.faces.new((g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1])).material_index = mat
        tube(self.bm, (x0 - .1, front(x0, z1) + at, z1 + .02), (x1 + .1, front(x1, z1) + at, z1 + .02), .018, FRAME, 6)

    def drawing(self, x, z, front, k, size=.42, tilt=4):
        """A child's drawing, stuck to the window so that whoever comes home sees it."""
        a, uv = math.radians(tilt), self.sh.loops.layers.uv.get("UVMap") or self.sh.loops.layers.uv.new("UVMap")
        given = self.sh.faces.layers.int.get("placed") or self.sh.faces.layers.int.new("placed")
        c = []
        for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
            p, q = (u - .5) * size, (v - .5) * size
            X, Z = x + p * math.cos(a) - q * math.sin(a), z + p * math.sin(a) + q * math.cos(a)
            c.append(((X, front(X, Z) + .035, Z), ((k % 2 + u) / 2, 1 - (k // 2 + 1 - v) / 2)))
        f = self.sh.faces.new([self.sh.verts.new(p) for p, _ in c])
        f.material_index, f[given] = self.paper, 1
        for l, (_, t) in zip(f.loops, c):
            l[uv].uv = t

    # ---- spaces
    def house(self, who, body, floors, depth, wall=None):
        """The front of a house: its own six sides, its floors, and a wall behind. Returns where the glass is."""
        bm = self.of(who)
        o = shrink(body.o, T + .05)
        front = lambda x, z: body.bow(x, z) + T * .5                             # noqa: E731
        far = max(front(x, z) for x, z in o) * 0 + min(front(x, z) for x, z in o) + depth
        ring = [[V((x, front(x, z) + T * .55, z)) for x, z in o], [V((x, max(far, front(x, z) + T), z)) for x, z in o]]
        vs = [[bm.verts.new(p) for p in r] for r in ring]
        for k in range(len(o)):
            f = bm.faces.new((vs[0][k], vs[0][(k + 1) % len(o)], vs[1][(k + 1) % len(o)], vs[1][k]))
            f.material_index = wall or self.warm
            f.normal_update()
            if f.normal.dot(V((sum(p[0] for p in o) / len(o), 0, sum(p[1] for p in o) / len(o))) - f.calc_center_median()) < 0:
                f.normal_flip()
        f = bm.faces.new([bm.verts.new((x, far - .02, z)) for x, z in o])
        f.material_index = wall or self.warm
        f.normal_update()
        if f.normal.y > 0:
            f.normal_flip()
        for z in floors:
            cut = clip(clip(o, 0, 1, z + .05), 0, -1, -(z - .25))
            a, b = min(p[0] for p in cut) + .02, max(p[0] for p in cut) - .02
            line = [(a, far - .05), (a, max(front(a, z), front(a, z - .2)) + T * .6), (b, max(front(b, z), front(b, z - .2)) + T * .6), (b, far - .05)]
            loft(bm, [[V((x, y, h)) for x, y in line] for h in (z - .2, z)], [WOOD], (WOOD, WOOD))
        self.far = far
        return front

    def box(self, who, body, k, y0, y1, z0, z1, deep=.95, watts=5, color=(1, .66, .38), kind=None):
        """A small space behind a window in a side: a curtain, something on the sill, light from the room."""
        bm = self.of(who)
        m, t, n = body.side(k)
        u0, u1 = sorted((body.at_height(k, z0), body.at_height(k, z1)))
        P = lambda y, u, d: m + t * u - n * d + V((0, y, 0))                     # noqa: E731
        up = 1 if t.z > 0 else -1
        lo, hi = (u0, u1) if up > 0 else (u1, u0)
        g, a, b = .10, T + .03, T + deep
        ring = [[P(y, u, d) for y, u in ((y0 - g, u0 - g), (y1 + g, u0 - g), (y1 + g, u1 + g), (y0 - g, u1 + g))] for d in (a, b)]
        mid = P((y0 + y1) / 2, (u0 + u1) / 2, (a + b) / 2)
        quads = [(ring[0][i], ring[0][(i + 1) % 4], ring[1][(i + 1) % 4], ring[1][i]) for i in range(4)] + [tuple(ring[1])]
        for q in quads:
            f = bm.faces.new([bm.verts.new(p) for p in q])
            f.material_index = self.warm
            f.normal_update()
            if f.normal.dot(mid - f.calc_center_median()) < 0:
                f.normal_flip()
        kind = kind if kind is not None else rnd.random()
        if kind < .75:                               # a curtain, drawn to one side
            s, w = rnd.choice((-1, 1)), rnd.uniform(.25, .55)
            c, q = ((y0, y0 + w) if s < 0 else (y1 - w, y1)), rnd.choice(self.curtain)
            N = 10
            vs = [[bm.verts.new(P(c[0] + (c[1] - c[0]) * i / N, u, a + .09 + .03 * math.sin(i * 2.1))) for u in (lo, hi)] for i in range(N + 1)]
            for i in range(N):
                bm.faces.new((vs[i][0], vs[i + 1][0], vs[i + 1][1], vs[i][1])).material_index = q
        foot = P((y0 + y1) / 2 + rnd.uniform(-.25, .25), lo, a + .25)
        if kind > .55 and abs(t.z) > .5:
            self.pot(foot.x, foot.y, foot.z - .06, 1.3)
        self.light(P((y0 + y1) / 2, hi * .8 + lo * .2, a + .42), watts, color, .12)

    # ---- the picture
    def finish(self, root, bake):
        whos = list(self.parts)
        one = bmesh.new()
        tag = one.faces.layers.int.new("who")
        for i, w in enumerate(whos):
            n = len(one.faces)
            merge(one, self.parts[w])
            one.faces.ensure_lookup_table()
            for f in one.faces[n:]:
                f[tag] = i
        used = sorted({f.material_index for f in one.faces})
        form.places(one)
        form.tint(one.faces, 1, one)
        me = bpy.data.meshes.new("Views")
        for f in one.faces:
            f.material_index = used.index(f.material_index)
        one.to_mesh(me)
        one.free()
        for u in used:
            me.materials.append(form.MATS[u])
        ob = bpy.data.objects.new("Views", me)
        bpy.context.scene.collection.objects.link(ob)
        me.uv_layers.new(name="Bake")
        me.uv_layers.active = me.uv_layers["Bake"]
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.0006, area_weight=0, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        shines = []
        for w, b in self.shine.items():
            if len(b.faces):
                shines.append((w, form.finish(b, w + "_Lamps", root)))
        path = f"{HERE}/window_views.jpg"
        if bake:
            self.bake(ob, path)
        img = bpy.data.images.load(path, check_existing=True)
        m = form.material("Life behind the windows", (0, 0, 0), 0, .9, 1.7)
        m.use_backface_culling = False
        nt = m.node_tree
        t, uv = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeUVMap")
        t.image, uv.uv_map = img, "UVMap"
        nt.links.new(uv.outputs[0], t.inputs[0]), nt.links.new(t.outputs[0], nt.nodes["Principled BSDF"].inputs["Emission Color"])
        who = np.empty(len(me.polygons), np.int32)
        me.attributes["who"].data.foreach_get("value", who)
        for i, w in enumerate(whos):                 # one part for each room
            b = bmesh.new()
            b.from_mesh(me)
            b.faces.ensure_lookup_table()
            bmesh.ops.delete(b, geom=[f for f in b.faces if who[f.index] != i], context="FACES")
            b.loops.layers.uv.remove(b.loops.layers.uv["UVMap"])
            b.faces.layers.int.remove(b.faces.layers.int["who"])
            b.loops.layers.float_color.remove(b.loops.layers.float_color["Tone"])
            for f in b.faces:
                f.material_index = 0
            q = bpy.data.meshes.new(w)
            b.to_mesh(q)
            b.free()
            q.uv_layers["Bake"].name = "UVMap"
            q.materials.append(m)
            form.kit.link(bpy.data.objects.new(w, q), root)
        bpy.data.objects.remove(ob)
        for w, s in shines:
            s.parent = bpy.data.objects[w]

    def bake(self, ob, path):
        import look
        sc = bpy.context.scene
        look.graphics(sc, 384)
        made = []
        for at, watts, color, size in self.lamps:
            d = bpy.data.lights.new("B", "POINT")
            d.energy, d.color, d.shadow_soft_size = watts, color, size
            o = bpy.data.objects.new("B", d)
            o.location = at
            sc.collection.objects.link(o)
            made.append(o)
        img = bpy.data.images.new("Bake", SIZE, SIZE, float_buffer=True)
        for s in ob.material_slots:
            nt = s.material.node_tree
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image, t.name = img, "BAKE"
            nt.nodes.active = t
        for o in bpy.data.objects:
            if o.name.startswith(("Collision", "Trigger")):
                o.hide_render = True
        sc.world = None
        ob.data.uv_layers.active = ob.data.uv_layers["Bake"]
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type="COMBINED", pass_filter={"DIRECT", "INDIRECT", "DIFFUSE", "TRANSMISSION", "EMIT"}, margin=6, use_clear=True)
        px = np.empty(SIZE * SIZE * 4, np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(-1, 4)
        lum = px[:, :3].max(1)
        top = np.percentile(lum[lum > .002], 96.5)
        px[:, :3] = 1 - np.exp(-px[:, :3] / top * 1.5)         # bright places bend toward white, as an eye sees them
        out = bpy.data.images.new("Views", SIZE, SIZE)
        out.pixels.foreach_set(px.ravel())
        out.filepath_raw, out.file_format = path, "JPEG"
        sc.render.image_settings.quality = 88
        out.save(quality=88)
        print("BAKED", os.path.basename(path), f"{top:.3f} is white, {os.path.getsize(path) / 1e6:.1f} MB", flush=True)
        for s in ob.material_slots:
            s.material.node_tree.nodes.remove(s.material.node_tree.nodes["BAKE"])
        for o in made:
            bpy.data.objects.remove(o)


def make(h):
    v = Views(h)
    H, W = h["houses"], h["wards"]
    red, cream, grey = v.curtain

    f = v.house("View_Room_Crew_Quarters", H["Port"], (1.5, 5.6), 7.5)          # the port house: a table, a stove, and the children's loft
    x = 8.66
    v.table(x - .3, f(x, 2.2) + 2.0, 1.5, 2.1, .95), v.bench(x - .3, f(x, 2) + 1.15, 1.5, 1.9), v.bench(x - .3, f(x, 2) + 2.85, 1.5, 1.9)
    v.pendant(x - .3, f(x, 2) + 2.0, 3.35, 5.4, 60)
    v.stove(x + 2.0, v.far - 1.0, 1.5, 5.4), v.shelf(x - 1.9, v.far - .25, 1.5, 1.5, 5)
    v.drape(x - 3.6, x - 2.5, 2.4, 5.1, f, red), v.drape(x + 2.6, x + 3.6, 2.4, 5.1, f, red)
    v.drape(x - 2.7, x - 2.0, 5.95, 7.9, f, cream), v.drape(x + 1.5, x + 2.6, 5.95, 7.9, f, cream)
    v.drawing(x - 1.0, 2.75, f, 0), v.drawing(x + 1.05, 2.8, f, 2, .36, -5), v.drawing(x + .2, 6.45, f, 3, .34, 3)
    v.bunk(x - 1.9, v.far - 1.3, 5.6, 2, quilt=WOOL), v.bunk(x + 1.3, v.far - 1.3, 5.6, 2, quilt=CREAM), v.bulb(x - .3, f(x, 6.4) + 1.1, 6.0, 26)
    rbox(v.bm, (x - .3, f(x, 6.4) + 1.1, 5.6), (.5, .4, .40), WOOD)

    f = v.house("View_Room_Officer_Quarters", H["Starboard"], (1.5, 5.6), 6.5)  # the starboard house: one bed, a desk, somebody who reads
    x = -8.66
    v.bunk(x - 1.2, f(x, 2) + 2.3, 1.5, quilt=FELT), v.table(x + 1.6, f(x, 2) + 1.3, 1.5, 1.3, .7), v.chair(x + 1.6, f(x, 2) + 2.1, 1.5)
    v.bulb(x + 1.25, f(x, 2) + 1.3, 2.24, 30, .08), v.shelf(x + 1.2, v.far - .25, 1.5, 2.2, 6)
    v.drape(x - 3.6, x - 1.5, 2.4, 5.1, f, grey), v.drape(x + 2.9, x + 3.5, 2.4, 5.1, f, grey)
    v.pot(x + .55, f(x, 2.5) + .45, 2.35, 2), v.pot(x + .1, f(x, 2.5) + .45, 2.35, 1.6), rbox(v.bm, (x + .3, f(x, 2.5) + .45, 2.30), (1.2, .3, .05), WOOD)
    v.shelf(x, v.far - .3, 5.6, 3.0, 4, green=True), v.pendant(x + .4, f(x, 6.5) + 1.6, 7.3, 8.6, 20), v.chair(x - .6, f(x, 6.5) + 1.5, 5.6, 160, WOOL)
    v.drawing(x + 1.4, 6.55, f, 1, .34, 6)

    f = v.house("View_Room_Commons", H["Top"], (7.6,), 11)                      # the hall: one long table, three lamps, the great hearth behind
    for y in (2.2, 4.3, 6.4):
        v.pendant(0, f(0, 9) + y, 10.0, 13.6, 52, r=.27)
    v.table(0, f(0, 8.5) + 4.4, 7.6, 1.3, 5.2)
    for s in (-1, 1):
        rbox(v.bm, (s * 1.05, f(0, 8.5) + 4.4, 8.0), (.36, 5.0, .06), FELT)
        rbox(v.bm, (s * 1.05, f(0, 8.5) + 4.4, 7.6), (.10, 4.4, .40), FRAME)
        v.shelf(s * 2.3, v.far - .3, 7.6, 1.6, 7, green=s > 0)
    v.stove(0, v.far - 1.2, 7.6, 13.5, 2.0, 90)
    v.drape(-3.9, -2.9, 8.5, 12.9, f, red), v.drape(2.9, 3.9, 8.5, 12.9, f, red)
    for i, s in enumerate((-1.4, -.45, .5, 1.45)):
        v.drawing(s, 8.78 + .05 * (i % 2), f, (i * 3) % 4, .34, (-4, 3, -2, 5)[i])

    lab, ward = (1, .84, .66), (1, .78, .58)
    f = v.house("View_Room_Medical", H["Lower_Port"], (-6.45, -3.1), 6.5, form.LINING)      # beds turned down, before anybody is in them
    for s in (-1.9, 0, 1.9):
        v.bunk(8.66 + s, f(8.66, -5.4) + 2.3, -6.45, quilt=WOOL)
        v.pendant(8.66 + s, f(8.66, -5.4) + 1.5, -4.2, -3.3, 15, ward, .13)
    v.shelf(7.4, v.far - .25, -6.45, 2.0, 5), v.shelf(9.9, v.far - .25, -6.45, 2.0, 5)
    v.drape(8.66 - 3.3, 8.66 - 2.5, -5.55, -3.35, f, cream), v.drape(8.66 + 2.5, 8.66 + 3.3, -5.55, -3.35, f, cream)

    f = v.house("View_Room_Science_Lab", H["Lower_Starboard"], (-6.45, -3.1), 6.5, form.LINING)
    for s in (-1.8, .2, 2.1):
        v.shelf(-8.66 + s, v.far - .3, -6.45, 1.7, 4, green=s != .2)
    v.table(-8.66, f(-8.66, -5.5) + 1.7, -6.45, 3.6, .8, .88), v.pendant(-9.5, f(-8.66, -5.5) + 1.7, -4.3, -3.3, 16, lab, .14), v.pendant(-7.8, f(-8.66, -5.5) + 1.7, -4.3, -3.3, 16, lab, .14)
    for i in range(7):                               # cores of old ice, standing in a rack
        lathe(v.bm, Matrix.Translation((-9.9 + i * .22, f(-8.66, -5.5) + 1.6, -5.57)), [(0, .05), (.3 + .06 * (i % 3), .05)], [GREY], (None, GREY), 10)
    v.chair(-8.2, f(-8.66, -5.5) + 2.5, -6.45, 15)

    f = v.house("View_Room_Bridge", h["WATCH"], (0,), 15, form.LINING)           # the watch room: dark, except where somebody is listening
    for x, mat in ((-.78, LEATHER), (.78, WOOL)):
        v.chair(x, -45.9, .12, 0, mat)
    rbox(v.bm, (0, -46.0, 0), (4.4, 3.3, .12), WOOD)
    rbox(v.bm, (0, -46.9, .12), (3.3, .95, .73), WOOD), rbox(v.bm, (0, -51.6, 0), (1.9, .7, .78), FRAME), v.chair(0, -50.9, 0)
    for x in (-.8, .8):
        v.pendant(x, -46.7, 2.5, 3.9, 16, r=.15)
    for s in (-1, 1):
        for y in (-48.8, -42.6):
            rbox(v.bm, (s * 3.3, y, 0), (.7, 1.7, .78), FRAME)
            v.light((s * 3.1, y, 1.5), 4)
    v.stove(-2.1, v.far - .8, 0, 3.8, 1, 10)

    for n, (name, b) in enumerate(W.items()):                                     # the wards: ready
        who = f"View_Ward_{n + 1:02d}"
        ang = h["WARDS"][n][1]
        cx, cz = h["centre"](ang, h["OUT_D"])
        floors = (cz - 2.9, cz + .35)
        f = v.house(who, b, floors, 9.5)
        for z in floors:
            for s in (-1.75, 1.75):
                for q in range(2):
                    v.bunk(cx + s, f(cx, z + 1) + 2.6 + q * 2.2, z, quilt=WOOL)
        v.bulb(cx, f(cx, floors[0] + 1) + 1.0, floors[0] + .75, 10, .09), rbox(v.bm, (cx, f(cx, floors[0] + 1) + 1.0, floors[0]), (.5, .4, .75), WOOD)
        v.light((cx, v.far - 1.5, floors[1] + 1.9), 7), v.light((cx, v.far - 1.5, floors[0] + 1.9), 7)
        v.drape(cx - 3.0, cx - 2.5, floors[0] + .8, cz + 2.4, f, cream), v.drape(cx + 2.5, cx + 3.0, floors[0] + .8, cz + 2.4, f, cream)
        bow = h["WARDS"][n][2]
        for k in range(6):
            if abs(h["between"](30 + 60 * k, ang)) < 91 and abs(b.side(k)[2].z) < .9:
                z = (floors[1] + .9) if b.side(k)[2].z > 0 else (floors[0] + .9)
                for y in range(bow + 12, bow + 44, 8):
                    v.box(who, b, k, y - .45, y + .45, z, z + 1, watts=1.2, kind=.3)

    for name, b in H.items():                                                     # the windows in the sides
        for s, y0, y1, z0, z1 in h["FLANKS"][name]:
            y = (y0 + y1) / 2
            who = {"Port": "View_Room_Crew_Quarters", "Starboard": "View_Room_Officer_Quarters" if y < -23.6 else "View_Room_Crew_Quarters_02", "Lower_Port": "View_Room_Medical", "Lower_Starboard": "View_Room_Science_Lab"}[name]
            v.box(who, b, s, y0, y1, z0, z1, watts=7 if "Lower" not in name else 4, color=(1, .66, .38) if "Lower" not in name else lab)
    for s, y0, y1, z0, z1 in h["watch_windows"]:
        y = (y0 + y1) / 2
        who = "View_Room_Bridge" if z0 > 0 else "View_Room_Transporter" if y < -45.4 else "View_Room_Security"
        v.box(who, h["WATCH"], s, y0, y1, z0, z1, watts=2 if z0 > 0 else 6, kind=1 if z0 > 0 else None)
        if s == 2 and abs(y + 45.2) < .1:                                         # the lamp without a switch
            v.bulb(-3.60, -45.2, 1.12, 9, .07)
    for s, y0, y1, z0, z1 in h["gap_windows"]:
        v.box("View_Hallway_01", h["CORE"], s, y0, y1, z0, z1, watts=8, kind=.9)
    for s, y0, y1, z0, z1 in h["keel_windows"]:
        if y0 > -20:
            v.box("View_Room_Warm", h["KEEL"], s, y0, y1, z0, z1, 1.3, 12, (1, .52, .24), .9)
    v.finish(h["HULL"], "bake" in h["PICK"])
