"""Pictures of small plants on a table, or in a real room.

    python ../tools/run_blender.py shoot_pots.py table <out.png> <node>=<x>,<y>[,<turn>[,<pot>]] ... [--at x,y,z] [--to x,y,z] [--fov 40] [--size 1920x1080] [--samples 64]
    python ../tools/run_blender.py shoot_pots.py <room.glb> <out folder> [--swap <json>] [--views <json>]

A pot is a node of pots/pots.glb, `bed` for bare soil all over the table, or `bare` for the table itself (a fifth number lifts it); +lid after a bowl puts its lid on; without one the plant gets a plain bucket. --back 1 puts the lamp behind, --grow 1 hangs the lamps of a greenhouse over the bed. A node is a top-level node of a kind's file, such as lily_a_fresh. --swap: {"Plant_01": "lily_a_fresh:180", ...} puts plants at nodes of the room, turned by so many degrees; null only hides what is there; --views: {"name": [[x, y, z], [x, y, z], fov], ...}
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kinds  # noqa: E402
import look  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:]


def opt(name, d):
    if name in A:
        i = A.index(name)
        v = A[i + 1]
        del A[i:i + 2]
        return v
    return d


vec = lambda t: tuple(float(x) for x in t.split(","))     # noqa: E731
AT, TO, FOV = vec(opt("--at", "0,-2.2,1.35")), vec(opt("--to", "0,0,.95")), float(opt("--fov", "40"))
SIZE, SAMPLES, SWAP, VIEWS, LIGHT = opt("--size", "1920x1080"), int(opt("--samples", "64")), opt("--swap", ""), opt("--views", ""), float(opt("--light", "1"))
BACK = opt("--back", "")
GROW = opt("--grow", "")
NIGHT = opt("--night", "")                                            # the lamps are out
SPLIT = opt("--split", "")                                            # a wall that parts the table in two
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.render.engine = "BLENDER_EEVEE_NEXT"
S.eevee.taa_render_samples = SAMPLES
S.eevee.use_raytracing, S.eevee.shadow_ray_count, S.eevee.shadow_step_count, S.eevee.shadow_pool_size = True, 2, 8, "1024"
S.render.resolution_x, S.render.resolution_y = map(int, SIZE.split("x"))
S.view_settings.view_transform, S.view_settings.look = "AgX", "AgX - Medium High Contrast"
w = bpy.data.worlds.new("w")
S.world, w.use_nodes = w, True
w.node_tree.nodes["Background"].inputs[0].default_value = (.6, .65, .75, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = .35
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
bpy.context.collection.objects.link(cam)
S.camera, cam.data.clip_start = cam, .01
MADE = {}
STILL = dict(stones=("stone_", "pebbles"), driftwood=("driftwood_",), pots=("ration_", "bowl_", "pot_", "vase_", "glass_"))      # what does not grow, by the folder of its file


def load(path):
    old, mats = set(bpy.data.objects), set(bpy.data.materials)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in old], [m for m in bpy.data.materials if m not in mats]


def plant(node):
    """The meshes of a plant by the name of its node: [(mesh, place under the node)]."""
    kind = next((kinds.SHAPES[s]["kind"] for s in sorted(kinds.SHAPES, key=len, reverse=True) if node.startswith(s)), None) or next(k for k, names in STILL.items() if node.startswith(names))
    if kind not in MADE:
        path = os.path.join(HERE, kind, kind + ".glb")
        new, mats = load(path)
        layers = [a.name for o in new if o.type == "MESH" and len(o.data.color_attributes) > 1 for a in o.data.color_attributes][:2]
        for m in mats:
            if m.name.endswith("leaves"):
                look.leaf_material(m, look.extras(path), layers)
            elif m.name.startswith(("Clear glass", "Water")):
                look.glass_material(m, dict(edge=.75, edge_power=4) if m.name[0] == "C" else dict(edge=.65, edge_power=5), .05 if m.name[0] == "C" else .12)
        MADE[kind] = {o.name: [(c.data, c.matrix_local.copy()) for c in o.children_recursive if c.type == "MESH" and not c.name.startswith("Collision")] for o in new if o.type == "EMPTY"}
        for o in new:
            bpy.data.objects.remove(o)
    return MADE[kind][node]


def put(node, matrix):
    node, lid = node.replace("+lid", ""), "+lid" in node
    for me, m in plant(node):
        if "_Lid" in me.name and not lid:
            continue
        o = bpy.data.objects.new(node, me)
        bpy.context.collection.objects.link(o)
        o.matrix_world = matrix @ m


def area(at, to, power, x, y, color):
    d = bpy.data.lights.new("l", "AREA")
    d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", x, y, power * LIGHT, color
    o = bpy.data.objects.new("l", d)
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


def shoot(path, at, to, fov):
    cam.location = at
    cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    cam.data.angle = math.radians(fov)
    S.render.filepath = path
    bpy.ops.render.render(write_still=True)


if A[0] == "table":
    from mathutils import Matrix

    def flat(name, color, rough, bump=0, size=40):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        t, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*color, 1), rough
        if bump:
            n, u, c = t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeBump"), t.nodes.new("ShaderNodeTexCoord")
            n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, u.inputs["Distance"].default_value = size, 10, bump
            t.links.new(c.outputs["Object"], n.inputs["Vector"]), t.links.new(n.outputs["Fac"], u.inputs["Height"]), t.links.new(u.outputs[0], b.inputs["Normal"])
        return m

    def box(x0, x1, y0, y1, z0, z1, m, r=.006):
        bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        o = bpy.context.object
        o.scale = (x1 - x0, y1 - y0, z1 - z0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        q = o.modifiers.new("b", "BEVEL")
        q.width, q.segments = r, 3
        o.data.materials.append(m)
    wall, top, soil, rim = flat("wall", (.20, .21, .22), .6, .001), flat("table", (.10, .105, .11), .5, .0005), flat("soil", (.030, .020, .013), .95, .012, 60), flat("rim", (.055, .065, .075), .45)
    box(-5, 5, 1.0, 1.1, 0, 3.4, wall), box(-5, 5, -5, 1.1, -.1, 0, wall)
    if any(",bare,-.74" not in a for a in A[2:]):                       # a table, unless all of them stand on the floor
        box(-1.9, 1.9, -.42, .36, .70, .74, top)
    if SPLIT:
        box(-.03, .03, -.36, 1.0, .74, 3.0, wall)
    T = .74
    for a in A[2:]:
        if a.startswith("stowburr_") and "loose" not in a:             # the pipe that it grows round
            x, y, z = (float(a.split("=")[1].split(",")[i]) for i in (0, 1, 4))
            bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=.055, depth=3, location=(x, y, T + z), rotation=(0, math.pi / 2, 0))
            bpy.ops.object.shade_smooth()
            bpy.context.object.data.materials.append(flat("pipe", (.16, .17, .175), .38, .0004, 30))
    for a in A[2:]:
        node, where = a.split("=")
        x, y, *turn = where.split(",")
        x, y, pot = float(x), float(y), turn[1] if len(turn) > 1 else ""
        if pot and pot not in ("bed", "bare"):
            if "soil" not in MADE:
                new, mats = load(os.path.join(HERE, "pots", "pots.glb"))
                for m in mats:
                    if m.name.startswith("Clear glass"):
                        look.glass_material(m, dict(edge=.75, edge_power=4))
                MADE["pots"] = {o.name: [(c.data, c.matrix_local.copy()) for c in o.children if c.type == "MESH"] for o in new if o.type == "EMPTY" and not o.name.startswith(("Soil_", "Stand_"))}
                MADE["soil"] = {o.name[5:]: o.location.z for o in new if o.name.startswith("Soil_")}
                MADE["stand"] = {o.name[6:]: o.location.z for o in new if o.name.startswith("Stand_")}
                for o in new:
                    bpy.data.objects.remove(o)
            for me, m in MADE["pots"][pot]:
                o = bpy.data.objects.new(pot, me)
                bpy.context.collection.objects.link(o)
                o.matrix_world = Matrix.Translation((x, y, T)) @ m
            put(node, Matrix.Translation((x, y, T + (MADE["stand"] if ("branch" in node or "dusk" in node) and pot in MADE["stand"] else MADE["soil"])[pot])) @ Matrix.Rotation(math.radians(float(turn[0])), 4, "Z"))
            continue
        if pot == "bare":
            put(node, Matrix.Translation((x, y, T + float(turn[2] if len(turn) > 2 else 0))) @ Matrix.Rotation(math.radians(float(turn[0])), 4, "Z"))
            continue
        if pot == "bed":
            if "bed" not in MADE:
                MADE["bed"] = True
                new, _ = load(os.path.join(HERE, "soil", "soil.glb"))
                tile = next(o for o in new if o.name == "soil_bed").data
                for i in range(-1, 2):
                    for j in range(-1, 2):
                        o = bpy.data.objects.new("soil", tile)
                        bpy.context.collection.objects.link(o)
                        o.location = i, j, T + .012
            put(node, Matrix.Translation((x, y, T + .016)) @ Matrix.Rotation(math.radians(float(turn[0])), 4, "Z"))
            continue
        q = .5 if "small" in node or "hang" in node else 1.
        h, r = .15 * q + .03, .145 * q + .01
        for r0, r1, z0, z1, m in ((r * .82, r, T, T + h, rim), (r * .965, r * .965, T + h - .006, T + h + .001, soil)):
            bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=r0, radius2=r1, depth=z1 - z0, location=(x, y, (z0 + z1) / 2))
            bpy.context.object.data.materials.append(m)
            if m is soil:
                bpy.context.object.location.z += .0015
        wire = kinds.SHAPES[node.rsplit("_", 1)[0]].get("wire")
        if wire:
            bpy.ops.mesh.primitive_cylinder_add(radius=.0016, depth=1.5, location=(x + wire[0], y + wire[1], T + h + .72))
            bpy.context.object.data.materials.append(rim)
            box(x - .30, x + .40, y + wire[1] + .01, y + wire[1] + .03, T, T + h + 1.5, wall, .003)
        put(node, Matrix.Translation((x, y, T + h - .004)) @ Matrix.Rotation(math.radians(float(turn[0])) if turn else 0, 4, "Z"))
    if NIGHT:                                            # the lamps are out: only the door stands open
        area((2.4, -2.2, 1.9), (0, .9, 1.4), 90, .5, 1.6, (.70, .80, 1))
        w.node_tree.nodes["Background"].inputs[1].default_value = .10
    elif SPLIT:
        for x in (-.55, .55):
            area((x, -1.3, 2.0), (x, 0, 1.1), 24, .7, .3, (1, .90, .78))
        area((0, -2.6, 2.6), (0, 0, 1), 14, 1.6, 1, (.9, .95, 1))
    elif GROW:
        area((0, -.1, 3.3), (0, -.1, 0), 150, 2.6, 1.4, (1, .97, .92)), area((-1.0, -2.6, 2.4), (0, 0, 1), 16, 1.6, 1.6, (.9, .95, 1))
    elif BACK:
        area((-.1, .9, 1.35), (0, 0, 1.1), 40, 1.6, 1.0, (1, .97, .92)), area((1.5, -2.2, 2.6), (0, 0, 1), 12, 1.2, 1.2, (.9, .95, 1))
    else:
        area((-1.4, -1.6, 3.2), (0, 0, .9), 95, .5, .5, (1, .95, .87)), area((2.4, -.6, 2.6), (0, 0, 1), 26, 1.2, 1.2, (.9, .95, 1)), area((0, .9, 2.9), (0, .2, .9), 22, 2.4, .2, (1, .97, .92))
    shoot(os.path.abspath(A[1]), AT, TO, FOV)
else:
    new, mats = load(os.path.abspath(A[0]))
    swap = json.load(open(SWAP)) if SWAP else {}
    for o in new:
        if o.name.startswith(("Collision", "Trigger", "Icosphere")):
            o.hide_render = True
    lamps = [o for o in new if o.type == "LIGHT"]
    print("lamps in the room:", len(lamps))
    for name, node in swap.items():
        o = bpy.data.objects.get(name)
        if o:
            loc, rot, _ = o.matrix_world.decompose()
            from mathutils import Matrix
            o.hide_render = True
            for c in o.children_recursive:
                c.hide_render = True
            if not node:
                continue
            node, *turn = node.split(":")
            put(node, Matrix.Translation(loc) @ (Matrix.Rotation(math.radians(float(turn[0])), 4, "Z") if turn else rot.to_matrix().to_4x4()))
        else:
            print("no node", name)
    for name, (at, to, fov) in json.load(open(VIEWS)).items():
        shoot(os.path.join(A[1], name + ".png"), at, to, fov)
