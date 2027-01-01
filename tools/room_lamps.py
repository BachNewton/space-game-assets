"""Puts real lamps in a room, one for every light it visibly has, as standard glTF lights (KHR_lights_punctual).

In a room's build script, after solid_room.close() and before the export:
    import room_lamps
    lamps = room_lamps.Lamps(root)
    parts = room_lamps.glowing("Walls", "Cabin light")                the glowing patches of an object, by material: each with its middle, size and direction
    lamps.add("Ceiling", room_lamps.round_(parts[0], 8), 200)         cuts a ring of light into 8 lamps, Lamp_Ceiling_01 to _08, that share 200 W
    lamps.add("Spots", room_lamps.glowing("CeilingFittings", "Cabin light"), 90, shape="disc")      a lamp for each round fitting
    lamps.report()
and pass  export_lights=True, export_extras=True  to bpy.ops.export_scene.gltf.

A lamp shines along its -Z. Its glTF light is a wide spot (or a point, for what shines all round) in candela, with a range in meters. These
go in the node's "extras", because glTF has no lights with a size:
    shape        strip, panel, disc or point
    width_m      across, or the diameter of a disc or point
    length_m     along length_axis; the same as width_m for a disc or point
    length_axis  which local axis the length runs along: "X" or "Y"
    surface      the material that glows, or "node/material" if it glows in more places than this: leave its light out, or it counts twice.
                 A * in the node stands for any ending, for a light from several panes: "Screen_Helm_*/Displays"
    alert        what the lamp does in an alert, in one word:
    power_loss   and what it does when the ship's power is gone. "same", "dim" (a quarter), "red" (red, at three times its strength: these lamps are faint ones), "off", "on" or "flash"
    full_cd      only on a lamp that is dark in the normal setting: the candela that "on" and "flash" mean

The file holds the normal setting. What glows at a lamp follows it: see WORDS. So lights that behave differently in one node need materials of their own.

Strength: `watts` is what an area light in Blender needs for the same light, in all the lamps of one call together. The file holds 683 / pi
candela for each of them, along the middle, so Blender's importer and as_area() below give the same light back.
In Blender, for baking and pictures, after importing the file:
    room_lamps.setting(lights, "alert")       switches the lamps, and what glows at them, to "normal", "alert" or "power_loss"
    room_lamps.as_area(lights)                turns the wide lamps into true area lights
    room_lamps.glow_for_the_eye()             glowing surfaces stay visible and leave the lighting to the lamps
"""
import fnmatch
import math
from collections import defaultdict

import bpy
import numpy as np
from mathutils import Matrix, Vector

LUMENS = 683                                     # per watt, as Blender's glTF exporter and importer count
DARK_AT = 15                                     # lux: a lamp's range ends where it gives this much. The rooms' own light is a few thousand


WORDS = dict(same=1, dim=.25, red=3, off=0, on=1, flash=1)        # the share of its strength that a lamp has then. Its surface follows, but never glows more than in the normal setting
RED = (1, .06, .03)
STANDBY = .05                                    # what a lamp's surface shows of its glow while the lamp is dark but ready


class Patch:
    """Some glowing faces: where they are, which way they face, how wide and long they are."""

    def __init__(self, mid, normal, area, surface):
        self.mids, self.normals, self.areas, self.surface = mid, normal, area, surface
        self.area = float(area.sum())
        c = (mid * area[:, None]).sum(0) / self.area
        self.middle = mid[np.argmin(np.linalg.norm(mid - c, axis=1))] if len(mid) > 8 else c      # on the surface, also when it bends
        n = (normal * area[:, None]).sum(0)
        self.flat = float(np.linalg.norm(n)) / self.area         # 1: flat. Near 0: shines all round
        self.normal = n / max(np.linalg.norm(n), 1e-9)
        d = mid - c
        w, v = np.linalg.eigh((d * area[:, None]).T @ d / self.area)
        self.along = v[:, 2]
        # a strip of even light has a spread of length / sqrt(12)
        self.length = max(math.sqrt(12 * max(w[2], 0)), 1e-3)
        self.width = self.area / self.length

    def side(self, d):
        """Only the faces that look in direction d: the shining side of a closed body."""
        ok = self.normals @ np.array(d, float) > .5
        return Patch(self.mids[ok], self.normals[ok], self.areas[ok], self.surface)


def glowing(name, material, split=True):
    """The connected glowing patches of an object, in world space and largest first. split=False: all of it as one."""
    bpy.context.view_layer.update()
    ob = bpy.data.objects[name]
    me, m = ob.data, np.array(ob.matrix_world)
    me.calc_loop_triangles()
    todo = [(t.polygon_index, np.array([me.vertices[i].co for i in t.vertices])) for t in me.loop_triangles if me.materials[t.material_index].name == material]
    if not todo:
        raise ValueError(f"nothing of {name} is made of {material}")
    poly, tri = [], []
    while todo:                                  # large faces count as many small ones, so that a patch can be cut anywhere
        f, q = todo.pop()
        long = np.linalg.norm(q - np.roll(q, -1, 0), axis=1)
        k = int(long.argmax())
        if long[k] > .25:
            a, b, c = q[k], q[(k + 1) % 3], q[(k + 2) % 3]
            todo += [(f, np.array([a, (a + b) / 2, c])), (f, np.array([(a + b) / 2, b, c]))]
        else:
            poly.append(f)
            tri.append(q)
    poly, tri = np.array(poly), np.array(tri) @ m[:3, :3].T + m[:3, 3]
    mid, nrm = tri.mean(1), np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]) * np.sign(np.linalg.det(m[:3, :3]))
    area = np.linalg.norm(nrm, axis=1) / 2
    nrm /= np.maximum(area * 2, 1e-12)[:, None]
    lead = {}

    def find(a):
        while lead.setdefault(a, a) != a:
            lead[a] = a = lead[lead[a]]
        return a
    keys = {f: [tuple(np.round(me.vertices[i].co, 4)) for i in me.polygons[f].vertices] for f in np.unique(poly)}
    for q in keys.values() if split else ():
        for a in q[1:]:
            lead[find(a)] = find(q[0])
    groups = defaultdict(list)
    for i, f in enumerate(poly):
        groups[find(keys[f][0]) if split else 0].append(i)
    out = [Patch(mid[g], nrm[g], area[g], f"{name}/{material}") for g in groups.values()]
    return sorted(out, key=lambda p: -p.area)


def joined(patches):
    """Several patches as one lamp."""
    return Patch(*(np.concatenate([getattr(p, k) for p in patches]) for k in ("mids", "normals", "areas")), patches[0].surface)


def cut(patch, n, key):
    """A patch in n parts with the same area each, in the order of key(middles)."""
    k = key(patch.mids)
    o = np.argsort(k, kind="stable")
    part = np.minimum((np.cumsum(patch.areas[o]) - patch.areas[o] / 2) / patch.area * n, n - 1e-6).astype(int)
    return [Patch(patch.mids[o][part == i], patch.normals[o][part == i], patch.areas[o][part == i], patch.surface) for i in range(n) if (part == i).any()]


def round_(patch, n, center=(0, 0)):
    """A ring or band, cut into n parts round a vertical axis."""
    return cut(patch, n, lambda q: np.arctan2(q[:, 1] - center[1], q[:, 0] - center[0]))


def row(patch, n):
    """A straight run, cut into n parts along its length."""
    return cut(patch, n, lambda q: q @ patch.along)


class Lamps:
    def __init__(self, root):
        self.root, self.count, self.made = root, defaultdict(int), []

    def add(self, area, patches, watts, color=(1, .93, .84), shape="strip", alert="same", power_loss="off", normal="on", toward=None, lift=.02, surface=None,
            parent=None, sizes=None, cone=160):
        """Lamps for patches, which share `watts` by their area. toward: a direction to shine in, or a function of the patch; otherwise away from
        the surface. lift: how far in front of it. sizes: (width, length), if not the patch's own. parent: what the lamps move with.
        normal="off": dark until an alert or a power loss calls for it. cone: degrees; narrow ones make a pool of light."""
        patches = patches if isinstance(patches, list) else [patches]
        total = sum(p.area for p in patches)
        for p in patches:
            self.count[area] += 1
            self.one(area, p, watts * p.area / total, color, shape, alert, power_loss, normal, toward(p) if callable(toward) else toward, lift, surface, parent, sizes, cone)

    def one(self, area, p, watts, color, shape, alert, power_loss, normal, toward, lift, surface, parent, sizes, cone):
        d = Vector(toward if toward is not None else p.normal).normalized()
        side = Vector(p.along) - d * d.dot(Vector(p.along))      # the length runs along local X
        side = side.normalized() if side.length > .1 else d.orthogonal().normalized()
        at = Matrix((side, (-d).cross(side), -d)).transposed().to_4x4()
        out = (p.mids - p.middle) @ np.array(d)   # a lamp is straight: where its surface bends, it hangs clear of the ends
        at.translation = Vector(p.middle) + d * (lift + (max(out.max(), 0) if shape != "point" else 0))
        name = f"Lamp_{area}_{self.count[area]:02d}"
        data = bpy.data.lights.new(name, "POINT" if shape == "point" else "SPOT")
        if shape != "point":
            data.spot_size, data.spot_blend = math.radians(cone), 1
        cd = LUMENS * watts / (4 * math.pi if shape == "point" else math.pi)
        data.energy, data.color = (0 if normal == "off" else cd / LUMENS * 4 * math.pi), color
        data.use_custom_distance, data.cutoff_distance = True, round(min(max(math.sqrt(cd / DARK_AT), 2), 30), 1)
        data.shadow_soft_size = .05
        ob = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(ob)
        ob.parent = parent or self.root
        bpy.context.view_layer.update()
        ob.matrix_world = at
        w, l = sizes or ((2 * math.sqrt(p.area / math.pi),) * 2 if shape in ("disc", "point") else (p.width, p.length))
        ob["shape"], ob["width_m"], ob["length_m"], ob["length_axis"] = shape, round(float(w), 3), round(float(l), 3), "X"
        ob["surface"] = surface or p.surface
        ob["alert"], ob["power_loss"] = alert, power_loss
        if normal == "off":
            ob["full_cd"] = round(cd)
        self.made.append((ob, cd))

    def report(self):
        areas = defaultdict(list)
        for ob, cd in self.made:
            areas[ob.name[5:-3]].append(cd)
        print(f"LAMPS {len(self.made)}: " + ", ".join(f"{k} {len(v)} x {sum(v) / len(v):,.0f} cd" for k, v in areas.items()))


def ours(objects):
    return [o for o in objects if o.type == "LIGHT" and o.name.startswith("Lamp_") and "shape" in o]


def setting(objects, name):
    """Switches a room's lamps and the glow of their surfaces to "normal", "alert" or "power_loss". Call it once, before as_area()."""
    done, ready = {}, set()
    for o in ours(objects):
        word = "same" if name == "normal" else o[name]
        full = o["full_cd"] / LUMENS * 4 * math.pi if "full_cd" in o else o.data.energy
        share = 0 if word == "same" and "full_cd" in o else WORDS[word]
        o.data.energy = full * share
        if word == "red":
            o.data.color = RED
        done[o["surface"]] = min(share, 1) or (STANDBY if "full_cd" in o else 0), word == "red", "full_cd" in o
    for surface, (share, red, waits) in done.items():
        node, _, mat = surface.rpartition("/")
        for ob in [q for q in bpy.data.objects if q.type == "MESH" and (fnmatch.fnmatchcase(q.name, node) or not node)]:
            for slot in ob.material_slots:
                m = slot.material
                if m and m.name.split(".")[0] == mat and m not in ready:      # lamps of one kind share a mesh, and so its material
                    m = slot.material = m.copy()
                    ready.add(m)
                    b = m.node_tree.nodes["Principled BSDF"]
                    b.inputs["Emission Strength"].default_value *= share / (STANDBY if waits else 1)
                    if red and not b.inputs["Emission Color"].links:
                        b.inputs["Emission Color"].default_value = (*RED, 1)


def glow_for_the_eye():
    """What glows stays visible, also in mirrors, but lights nothing: the lamps do that."""
    for m in bpy.data.materials:
        b = m.node_tree.nodes.get("Principled BSDF") if m.use_nodes else None
        if b and b.inputs["Emission Strength"].default_value > 0 and not b.inputs["Emission Strength"].links:
            nt, s = m.node_tree, b.inputs["Emission Strength"]
            path, no, k = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeMath")
            no.operation, no.inputs[0].default_value = "SUBTRACT", 1
            k.operation, k.inputs[1].default_value = "MULTIPLY", s.default_value
            nt.links.new(path.outputs["Is Diffuse Ray"], no.inputs[1])
            nt.links.new(no.outputs[0], k.inputs[0])
            nt.links.new(k.outputs[0], s)


def as_area(objects):
    """Turns wide lamps into area lights with the size in their extras and the same strength. Narrow ones stay spots, with a soft edge to their shadows."""
    out = ours(objects)
    for o in out:
        old = o.data
        if old.type != "SPOT" or old.spot_size < 2:
            old.shadow_soft_size = o["width_m"] / 2
        else:
            new = bpy.data.lights.new(old.name, "AREA")
            new.energy, new.color = old.energy / 4, old.color
            new.shape = "DISK" if o["shape"] == "disc" else "RECTANGLE"
            new.size, new.size_y = (o["length_m"], o["width_m"]) if o["length_axis"] == "X" else (o["width_m"], o["length_m"])
            o.data = new
        o.visible_camera = o.visible_glossy = False
    return out
