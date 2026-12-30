"""Builds what happens to the College's ships and what they leave in space.

Run:  blender --background --factory-startup --python build_extras.py -- [--final] [damaged wreck derelict beacon satellites airlock]
Needs build_ship.py, second_memory.blend and lorune_eva.blend beside it. With no names it builds everything.

Writes damage/second_memory_damaged.glb, damage/second_memory_wreck.glb, space/derelict.glb, space/beacon.glb,
space/satellite_a.glb, space/satellite_b.glb and renders/28 and 31 to 35.
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_ship as kit
from build_ship import (box, beam, lathe, finish, animate, collider, empty, export, link, axis, marker, port, Hull, lit_pane, recess, boolean, cutter,
                        shield_emitter, hatch, cluster, ALONG, I, HULL, MOSS, COPPER, FRAME, SEAM, GLASS, LAMP, LILAC)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FULL = "--final" in ARGS
WANT = [a for a in ARGS if not a.startswith("--")] or ["damaged", "wreck", "derelict", "beacon", "satellites", "airlock"]
SCORCH = DEAD = FADED = OLD = None
Z_ = Vector((0, 0, 1))


def materials():
    """Fresh kit materials plus the ones only wrecks need."""
    global SCORCH, DEAD, FADED, OLD
    kit.MATS.clear()                                   # each build starts from an emptied file
    kit.make_materials()
    kit.MATS += [kit.material("Scorched plating", (.022, .019, .017), metallic=.2, rough=.85), kit.material("Dead light", (.05, .045, .05), rough=.3),
                 kit.material("Faded cream", (.26, .235, .18), metallic=.15, rough=.8), kit.material("Faded moss", (.055, .070, .040), metallic=.15, rough=.8)]
    SCORCH, DEAD, FADED, OLD = range(len(kit.MATS) - 4, len(kit.MATS))


def index_of(mat):
    base = mat.name.split(".")[0]
    return next((i for i, m in enumerate(kit.MATS) if m.name.split(".")[0] == base), HULL)


def sky(key=(-.35, .75, -.55)):
    scene = bpy.context.scene
    if "Space" not in bpy.data.worlds:
        with bpy.data.libraries.load(os.path.join(HERE, "second_memory.blend")) as (src, dst):
            dst.worlds = ["Space"]
    scene.world = bpy.data.worlds["Space"]
    for toward, energy, color, angle in ((key, 4.0, (1, .93, .82), 2), ((.75, -.70, .05), 1.8, (.55, .72, 1), 2), ((-.2, .4, 1), .9, (.55, .62, .95), 30), ((-.6, .5, .1), .9, (.8, .82, 1), 30)):
        d = bpy.data.lights.new("Sun", "SUN")
        d.energy, d.color, d.angle = energy, color, math.radians(angle)
        link(bpy.data.objects.new("Sun", d)).rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()
    cam = link(bpy.data.objects.new("Extras camera", bpy.data.cameras.new("Extras camera")))
    cam.data.clip_end = 5000
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 48 if FULL else 16
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = (1600, 900) if FULL else (800, 450)
    scene.use_nodes = True
    ct = scene.node_tree
    if not any(n.type == "GLARE" for n in ct.nodes):
        layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
        comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
        glare = ct.nodes.new("CompositorNodeGlare")
        glare.glare_type = "BLOOM"
        for k, v in (("Threshold", 1.2), ("Strength", .25), ("Size", .4)):
            if k in glare.inputs:
                glare.inputs[k].default_value = v
        ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
        ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
    return cam


def shoot(name, cam, obs, direction, lens=55, margin=.90, up=(0, 0, 1)):
    """Fits the objects in the frame from the given direction."""
    bpy.context.view_layer.update()
    cloud = np.concatenate([np.array([o.matrix_world @ v.co for v in list(o.data.vertices)[::3]]) for o in obs if len(o.data.vertices)])
    back = Vector(direction).normalized()
    right = Vector(up).cross(back).normalized()
    rot = Matrix((right, back.cross(right), back)).transposed()
    p = cloud @ np.array(rot)
    cam.data.lens = lens
    tx = cam.data.sensor_width / 2 / lens * margin
    ty = tx * 9 / 16
    r, l = (p[:, 0] + tx * p[:, 2]).max(), (-p[:, 0] + tx * p[:, 2]).max()
    t, b = (p[:, 1] + ty * p[:, 2]).max(), (-p[:, 1] + ty * p[:, 2]).max()
    cam.matrix_world = Matrix.Translation(rot @ Vector(((r - l) / 2, (t - b) / 2, max((r + l) / 2 / tx, (t + b) / 2 / ty)))) @ rot.to_4x4()
    bpy.context.scene.render.filepath = os.path.join(HERE, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)


def count(obs):
    n = 0
    for o in obs:
        if o.type == "MESH" and not o.hide_render:
            o.data.calc_loop_triangles()
            n += len(o.data.loop_triangles)
    return n


def torn(p, seed, size=1.0):
    return noise.noise(p * .35 + Vector((seed * 7.1, 0, 0))) * size + noise.noise(p * 1.3 + Vector((0, seed * 3.3, 0))) * size * .45


def structure(bm, m, half_w, half_h, length, seed, stub=True):
    """What a hull is made of, laid out along local Z: frames, two decks, a bulkhead, pipes and cables."""
    rnd = random.Random(seed)
    for k in range(int(length / 1.5) + 1):
        z = k * 1.5
        for e in (-1, 1):
            beam(bm, m, (-half_w * .93, e * half_h * .90, z), (half_w * .93, e * half_h * .90, z), .20, FRAME)
            beam(bm, m, (e * half_w * .93, -half_h * .90, z), (e * half_w * .93, half_h * .90, z), .20, FRAME)
    for y in (-.28, .34):                              # decks end at ragged lengths
        x = -half_w * .92
        while x < half_w * .9:
            w = rnd.uniform(.7, 1.5)
            box(bm, m, (x + w / 2, half_h * y, length / 2 + rnd.uniform(-.9, .6)), (w * .97, .12, length + rnd.uniform(-1.0, 1.4)), HULL if rnd.random() < .6 else SCORCH)
            x += w
    for k in range(9):
        x, y, reach = rnd.uniform(-.8, .8) * half_w, rnd.choice((-.6, .05, .62)) * half_h, length + rnd.uniform(-.5, 2.2)
        bend = (x + rnd.uniform(-.5, .5), y + rnd.uniform(-.5, .5), reach + .8)
        c = (COPPER, FRAME, COPPER, LILAC if k == 2 else SEAM)[k % 4]
        beam(bm, m, (x, y, 0), (x, y, reach), .16, c)
        beam(bm, m, (x, y, reach), bend, .15, c)
    for k in range(3):                                 # cabin walls
        x = (-.45 + k * .45) * half_w
        box(bm, m, (x, half_h * .03, length * .4), (.08, half_h * .60, length * .8), MOSS if k % 2 else HULL)


def ship_scene():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "second_memory.blend"))
    materials()
    for o in list(bpy.data.objects):
        if o.name.startswith("MarginNote") or o.type in ("LIGHT", "CAMERA") or o.name.startswith(("Aim", "Shield", "Beam away", "Effects")):
            bpy.data.objects.remove(o)
    root = bpy.data.objects["SecondMemory"]
    for o in root.children_recursive:
        o.hide_render = o.name.startswith(("Collision", "Trigger"))
        for t in (o.animation_data.nla_tracks if o.animation_data else ()):
            t.mute = True
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    return root


def soot(root, wounds):
    """Smoke stain as a vertex color that multiplies the plating: black at the lip of a hole, fading to nothing."""
    bpy.context.view_layer.update()
    frames = [(m.inverted(), size, n) for n, (m, size, _) in enumerate(wounds)]

    def shade(p):
        least = 1.0
        for inv, size, n in frames:
            q = inv @ p
            r = math.hypot(q.x / size[0], q.y / size[1]) + max(0, abs(q.z) - 2.5) * .5
            if r < 2.0:
                t = min(max((r + noise.noise(q * .45 + Vector((n * 9.1, 0, 0))) * .30 - .70) / .95, 0), 1)
                least = min(least, .05 + .95 * t * t * (3 - 2 * t))
        return least
    for o in [o for o in root.children_recursive if o.type == "MESH" and not o.hide_render]:
        tone = [shade(o.matrix_world @ v.co) for v in o.data.vertices]
        if o.name.startswith("Breach"):                 # what the hole lays open stays readable
            tone = [max(g, .6) for g in tone]
        if o.name.startswith("TornPlating"):
            tone = [max(g, .30) for g in tone]
        if o.name.startswith("Ribbon_") and o.name.endswith("_Hull"):          # broad plating carries its soot as a texture
            tone = [1.0] * len(tone)
        if not tone:
            continue
        if o.data.users > 1 and min(tone) < .98:
            o.data = o.data.copy()
        if "Soot" in o.data.color_attributes:
            continue
        paint = o.data.color_attributes.new("Soot", "FLOAT_COLOR", "POINT")
        paint.data.foreach_set("color", [c for g in tone for c in (g, g, g, 1)])
        o.data.color_attributes.active_color = paint
    for m in {s_.material for o in root.children_recursive if o.type == "MESH" and not o.hide_render for s_ in o.material_slots if s_.material}:
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        if m.name.split(".")[0] not in ("Cream plating", "Moss plating", "Aged copper", "Frame alloy", "Smoked glass") or b.inputs["Base Color"].is_linked:
            continue
        mix, col = nt.nodes.new("ShaderNodeMix"), nt.nodes.new("ShaderNodeVertexColor")
        mix.data_type, mix.blend_type, col.layer_name = "RGBA", "MULTIPLY", "Soot"
        mix.inputs["Factor"].default_value = 1
        mix.inputs[6].default_value = b.inputs["Base Color"].default_value
        nt.links.new(col.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])


SOOT = None


def soot_material():
    """Soft dark smear, thickest at the wound and drawn out toward the stern. The texture's V axis runs aft."""
    global SOOT
    if SOOT is None:
        N = 512
        v, u = np.meshgrid(np.linspace(-1.8, 3.2, N), np.linspace(-2.2, 2.2, N), indexing="ij")
        soft, fine = kit.noise2(N, N, 3, 41), kit.noise2(N, N, 14, 43)
        streak = np.fft.ifft(np.fft.fft(fine, axis=0) * np.exp(-(np.fft.fftfreq(N) * N / 3.0)[:, None] ** 2), axis=0).real
        streak /= streak.std()
        r = np.hypot(u, np.where(v < 0, v * 1.05, v * .52)) + .13 * soft + .10 * streak * np.clip(v, 0, 1.5)
        t = np.clip((r - .62) / 1.05, 0, 1)
        a = .94 * (1 - t * t * (3 - 2 * t)) ** 1.25
        rim = np.minimum(np.minimum(u + 2.2, 2.2 - u) / .4, np.minimum(v + 1.8, 3.2 - v) / .5)
        a *= np.clip(rim, 0, 1)
        px = np.empty((N, N, 4), np.float32)
        px[..., :3], px[..., 3] = (.016, .014, .013), a
        img = bpy.data.images.new("Soot", N, N, alpha=True)
        img.pixels.foreach_set(px.ravel())
        img.file_format = "PNG"
        img.pack()
        SOOT = kit.material("Soot", (.016, .014, .013), rough=.95)
        nt = SOOT.node_tree
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image, tex.extension = img, "EXTEND"
        nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
        nt.links.new(tex.outputs["Alpha"], nt.nodes["Principled BSDF"].inputs["Alpha"])
        SOOT.surface_render_method = "BLENDED"
    return SOOT


def soot_decal(root, n, m, size, ob):
    """Lays the soot over the plating: a copy of the hull's own faces round the hole, lifted 4 cm, so it follows every curve."""
    turn, normal = m.to_3x3(), (m.to_3x3() @ Vector((0, 0, 1))).normalized()
    aft = 1 if (turn @ Vector((0, 1, 0))).y > 0 else -1
    inv, world = m.inverted(), ob.matrix_world
    bm = bmesh.new()
    uv, made = bm.loops.layers.uv.new("UVMap"), {}

    def place(q):
        """Depth counts as distance too, so the soot fades out where the hull curves away."""
        x, y = q.x / size[0], q.y * aft / size[1]
        flat = max(math.hypot(x, y), .35)
        far = math.hypot(flat, max(0, abs(q.z) - .35) * 1.3 / size[0]) / flat
        return (x * far + 2.2) / 4.4, (y * far + 1.8) / 5

    ob.data.calc_loop_triangles()                                  # the same triangles the hull is drawn with, so the two never cross
    for p in ob.data.loop_triangles:
        out = (world.to_3x3() @ p.normal).normalized()
        if out.dot(normal) < -.10 or p.area < 1e-8:
            continue
        pts = [world @ ob.data.vertices[i].co for i in p.vertices]
        flat = [place(inv @ q) for q in pts]
        near = abs((inv @ (sum(pts, Vector()) / 3)).z) < 5
        us, vs = zip(*flat)
        if not near or max(us) < 0 or min(us) > 1 or max(vs) < 0 or min(vs) > 1:
            continue
        if ob.data.materials[p.material_index].name.startswith(kit.MATS[SCORCH].name):      # the cut edge of the hole is not plating
            continue
        verts = [made.setdefault(i, bm.verts.new(q)) if i not in made else made[i] for i, q in zip(p.vertices, pts)]
        if bm.faces.get(verts):
            continue
        face = bm.faces.new(verts)
        face.smooth = True
        for loop, c in zip(face.loops, flat):
            loop[uv].uv = c
    bm.normal_update()
    lift = {v: v.normal.copy() for v in bm.verts}
    for v, d in lift.items():
        v.co += d * .04
    me = bpy.data.meshes.new(f"Soot_{n + 1:02d}")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(soot_material())
    link(bpy.data.objects.new(me.name, me), root).visible_shadow = False


def drop_scraps(bm):
    """Deletes small loose parts that touch nothing, left over from cutting shared meshes."""
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    isle, parts = {}, []
    for f0 in bm.faces:
        if f0 in isle:
            continue
        isle[f0], todo, part = len(parts), [f0], [f0]
        while todo:
            for v in todo.pop().verts:
                for f in v.link_faces:
                    if f not in isle:
                        isle[f] = len(parts)
                        todo.append(f)
                        part.append(f)
        parts.append(part)
    tree, faces, loose = BVHTree.FromBMesh(bm), list(bm.faces), []
    for k, part in enumerate(parts):
        vs = {v for f in part for v in f.verts}
        lo, hi = Vector(map(min, zip(*(v.co for v in vs)))), Vector(map(max, zip(*(v.co for v in vs))))
        if (hi - lo).length < 4 and not any(isle[faces[i]] != k for v in vs for _, _, i, _ in tree.find_nearest_range(v.co, .12)):
            loose += vs
    bmesh.ops.delete(bm, geom=list(set(loose)), context="VERTS")
    return len(set(loose))


# ================================================================ battle damage: breached and scorched, still flying
def damaged():
    root = ship_scene()
    look = Vector((.80, -.30, .52)).normalized()
    hurt = [("Ribbon_Upper_Hull", 13.0, (4.2, 5.4, 2.8)), ("Ribbon_Lower_Hull", -18.0, (4.4, 5.6, 2.8)),
            ("Ribbon_Lower_Hull", -47.0, (3.4, 4.6, 1.5)), ("Ribbon_Upper_Hull", -53.4, (2.8, 3.6, 1.4))]
    wounds = []
    for n, (name, y, size) in enumerate(hurt):
        ob = bpy.data.objects[name]
        turn = ob.matrix_world.to_3x3()
        # broad outer plating near y, facing the open side; small faces are trim and window frames
        best = max((p for p in ob.data.polygons if p.area > 1.0 and abs((ob.matrix_world @ p.center).y - y) < 5.0),
                   key=lambda p: (turn @ p.normal).dot(look) * 2 + (ob.matrix_world @ p.center).dot(look) * .10 - abs((ob.matrix_world @ p.center).y - y) * .08)
        hit, normal = ob.matrix_world @ best.center, (turn @ best.normal).normalized()
        side = normal.cross(Vector((0, 1, 0)) if abs(normal.y) < .9 else Vector((1, 0, 0))).normalized()
        m = Matrix.Translation(hit) @ Matrix((side, normal.cross(side), normal)).transposed().to_4x4()
        wounds.append((m, size, name))
        slots = {index_of(mt): i for i, mt in enumerate(ob.data.materials)}
        ob.data.materials.append(kit.MATS[SCORCH])
        burnt = len(ob.data.materials) - 1
        bm = bmesh.new()                               # the hole itself
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
        for v in bm.verts:
            v.co = Vector((v.co.x * size[0] * .72, v.co.y * size[1] * .72, v.co.z * size[2])) * (1 + torn(v.co * 4, n, .55))
        for f in bm.faces:
            f.material_index = SCORCH
        hole = finish(bm, "Hole", None, m)
        hole.data.materials.clear()
        bpy.context.view_layer.update()
        before = len(ob.data.polygons)
        boolean(ob, hole)
        inv = m.inverted()
        for p in ob.data.polygons:                     # new faces inside the wound are burnt too
            q = inv @ p.center
            deep = math.sqrt((q.x / size[0] / .72) ** 2 + (q.y / size[1] / .72) ** 2 + (q.z / size[2]) ** 2)
            if deep < 1.35 and (inv.to_3x3() @ turn @ p.normal).dot(q) < -.25 * q.length:
                p.material_index = burnt
        bm = bmesh.new()
        rnd = random.Random(n)
        for k in range(5):                             # ribs, torn decks and pipes across the opening
            y_ = (-.55 + k * .275) * size[1]
            beam(bm, m, (-size[0] * .66, y_, -.35), (size[0] * (.66 if k % 2 else .05), y_, -.35 - .1 * k), .22, FRAME)
        for z in (-size[2] * .36, -size[2] * .72):
            for k in range(6):
                w = size[0] * .22
                box(bm, m, ((-.55 + k * .22) * size[0], rnd.uniform(-.25, .25) * size[1], z), (w * .94, size[1] * rnd.uniform(.5, 1.1), .10), (HULL, MOSS, SCORCH)[k % 3])
        for k in range(8):
            x, z = rnd.uniform(-.5, .5) * size[0], rnd.uniform(-.8, -.2) * size[2]
            a, b = Vector((x, -.62 * size[1], z)), Vector((x + rnd.uniform(-.4, .4), rnd.uniform(-.2, .5) * size[1], z + rnd.uniform(-.2, .5)))
            beam(bm, m, a, b, .13, LILAC if k in (1, 5) else COPPER)
        petals = bmesh.new()
        for k in range(14):                            # plating peeled outward, clean outside and burnt within
            a = 2 * math.pi * k / 14 + rnd.uniform(-.1, .1)
            p = Vector((math.cos(a) * size[0] * .70, math.sin(a) * size[1] * .70, .05))
            out = Vector((math.cos(a), math.sin(a), rnd.uniform(.5, 1.6))).normalized()
            t = Vector((-math.sin(a), math.cos(a), 0))
            w, l = rnd.uniform(.35, .7), rnd.uniform(.35, .85)
            v = [petals.verts.new(m @ q) for q in (p - t * w, p + t * w, p + t * w * .3 + out * l, p - t * w * .5 + out * l * .7)]
            v += [petals.verts.new(m @ (q - out.cross(t) * .06)) for q in (p - t * w, p + t * w, p + t * w * .3 + out * l, p - t * w * .5 + out * l * .7)]
            for idx in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
                petals.faces.new([v[i] for i in idx]).material_index = SCORCH if idx[0] == 7 else HULL if k % 3 else MOSS
        finish(petals, f"TornPlating_{n + 1:02d}", root)
        finish(bm, f"Breach_{n + 1:02d}", root)
        marker(f"Breach_{n + 1:02d}_Vent", root, hit, normal)
    dark = 0
    for o in root.children_recursive:                  # power is out amidships and along the lower hull
        if o.type != "MESH" or o.hide_render:
            continue
        mats = o.data.materials
        lit = [i for i, mt in enumerate(mats) if index_of(mt) in (LAMP, LILAC)]
        if not lit:
            continue
        if o.data.users > 1:
            o.data = o.data.copy()
        o.data.materials.append(kit.MATS[DEAD])
        for p in o.data.polygons:
            y = (o.matrix_world @ p.center).y
            if p.material_index in lit and (-26 < y < 16 or noise.noise(Vector((round(y / 3) * 5.3, 1.7, 0))) > .15):
                p.material_index = len(o.data.materials) - 1
                dark += 1
    cover = bpy.data.objects["FTL_Cover_1"]            # one drive cover hangs off a broken hinge
    cover.animation_data_clear()
    for key in [k for k in cover.keys() if k.startswith("rest_")]:
        del cover[key]
    bpy.context.view_layer.update()
    corners = [cover.matrix_world @ Vector(c) for c in cover.bound_box]
    fore = min(c.y for c in corners)
    hinge = sum((c for c in corners if c.y < fore + .5), Vector()) / max(1, sum(c.y < fore + .5 for c in corners))
    outward = Vector((hinge.x, 0, hinge.z)).normalized()
    swing = Matrix.Rotation(math.radians(13), 4, Vector((0, 1, 0)).cross(outward) * -1)       # aft end hangs outward from the forward hinge
    cover.matrix_world = Matrix.Translation(hinge) @ swing @ Matrix.Translation(-hinge) @ cover.matrix_world
    for name in sorted({w[2] for w in wounds}):         # every cut is made: settle the triangles, so hull and soot share them
        me = bpy.data.objects[name].data
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    soot(root, wounds)
    for n, (m, size, name) in enumerate(wounds):
        soot_decal(root, n, m, size, bpy.data.objects[name])
    first = {}                                         # the opened file and the kit each bring their own copy of a material: keep one
    for o in root.children_recursive:
        for slot in (o.material_slots if o.type == "MESH" else ()):
            if slot.material:
                slot.material = first.setdefault(slot.material.name.split(".")[0], slot.material)
    os.makedirs(os.path.join(HERE, "damage"), exist_ok=True)
    export(root, os.path.join("damage", "second_memory_damaged.glb"))
    for o in root.children_recursive:
        for t in (o.animation_data.nla_tracks if o.animation_data else ()):
            t.mute = True
    seen = [o for o in root.children_recursive if o.type == "MESH" and not o.hide_render]
    print("WOUNDS", [(w[2], tuple(round(v, 1) for v in w[0].translation)) for w in wounds], "cover centre", [round(v, 1) for v in sum((cover.matrix_world @ Vector(c) for c in cover.bound_box), Vector()) / 8])
    print("DAMAGED triangles", count(seen), "dark lamp faces", dark, "breaches", len(wounds))
    cam = sky((-.10, .80, -.62))
    shoot("31_damaged", cam, seen, (.80, -.95, .42))


# ================================================================ the wreck: six drifting pieces, each broken open
def wreck():
    root = ship_scene()
    parts = [o for o in root.children_recursive if o.type == "MESH" and not o.hide_render and not o.name.startswith(("BayField", "DriveGlow"))]
    low = ("Ribbon_Lower", "Hangar", "BayClamp", "BeamEmitter_2", "SpacewalkRail_Lower", "RibbonLight_Lower")
    CUTS = (-38.0, -7.0, 24.0)

    def bucket(o, k):
        if o.name.startswith(("FTL_Cover_1", "FTL_Coil_1")):
            return 5
        if k:
            return k + 1
        cs = [(o.matrix_world @ Vector(c)).z for c in o.bound_box]
        return 1 if o.name.startswith(low) or (min(cs) + max(cs)) / 2 < -5.2 else 0

    pieces = [bmesh.new() for _ in range(6)]
    ends = []
    for o in parts:
        for k in range(4):
            lo, hi = ((-999,) + CUTS)[k], (CUTS + (999,))[k]
            ys = [(o.matrix_world @ Vector(c)).y for c in o.bound_box]
            if max(ys) < lo or min(ys) > hi:
                continue
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bm.transform(o.matrix_world)
            for f in bm.faces:
                f.material_index = index_of(o.data.materials[f.material_index]) if len(o.data.materials) else HULL
                if f.material_index in (LAMP, LILAC):
                    f.material_index = DEAD
            for plane, sign in ((lo, 1), (hi, -1)):
                if abs(plane) > 900 or not min(ys) < plane < max(ys):
                    continue
                for _ in range(2):                     # finer near the break, so it tears instead of slicing
                    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 1.6 and min(abs(v.co.y - plane) for v in e.verts) < 3.0], cuts=1)
                cut = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, plane, 0), plane_no=(0, 1, 0), clear_inner=sign > 0, clear_outer=sign < 0)
                rim = [v for v in cut["geom_cut"] if isinstance(v, bmesh.types.BMVert)]
                if o.name.startswith("Ribbon_") and o.name.endswith("_Hull") and len(rim) > 8:
                    pts = np.array([v.co for v in rim])
                    c = pts.mean(0)
                    w, ax = np.linalg.eigh(np.cov((pts - c).T))
                    n_, b_ = Vector(ax[:, 1]).normalized(), Vector(ax[:, 2]).normalized()
                    t_ = b_.cross(n_).normalized()
                    ends.append((bucket(o, k), Vector(c), b_, n_, t_ if t_.y * -sign > 0 else -t_, *[np.abs((pts - c) @ np.array(q)).max() for q in (b_, n_)]))
                for v in rim:
                    v.co.y += sign * abs(torn(v.co, 5, 3.2))
                for f in bm.faces:
                    if abs(f.calc_center_median().y - plane) < 1.4 + 1.8 * abs(torn(f.calc_center_median(), 2, 1.5)):
                        f.material_index = SCORCH
            home = bucket(o, k)
            low_bits = set()
            bm.verts.index_update()
            if home == 0:                              # small fixtures that sit on the lower hull go with it, even from a shared mesh
                seen = set()
                for v0 in bm.verts:
                    if v0 in seen:
                        continue
                    seen.add(v0)
                    isle, todo = [v0], [v0]
                    while todo:
                        for e in todo.pop().link_edges:
                            for v in e.verts:
                                if v not in seen:
                                    seen.add(v)
                                    isle.append(v)
                                    todo.append(v)
                    zs = [v.co.z for v in isle]
                    if max(zs) - min(zs) < 4 and (max(zs) + min(zs)) / 2 < -4.5:
                        low_bits.update(isle)
            for target, drop in ((home, low_bits), (1, set(bm.verts) - low_bits)) if low_bits else ((home, set()),):
                part = bm.copy()
                part.verts.ensure_lookup_table()
                gone = {v.index for v in drop}
                bmesh.ops.delete(part, geom=[v for v in part.verts if v.index in gone], context="VERTS")
                me = bpy.data.meshes.new("tmp")
                part.to_mesh(me)
                part.free()
                pieces[target].from_mesh(me)
                bpy.data.meshes.remove(me)
            bm.free()
    for n, (k, c, b, nn, t, hw, hh) in enumerate(ends):    # decks, frames and pipes standing out of every broken ribbon
        inner = min(hw, 6.0), min(hh, 2.6)
        bb = b if b.cross(nn).dot(t) > 0 else -b
        m = Matrix.Translation(c - t * 3.6) @ Matrix((bb, nn, t)).transposed().to_4x4()
        structure(pieces[k], m, *inner, 4.2, n)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    top = empty("SecondMemory_Wreck")
    spread = [((-3, -13, 6), (12, -8, 9)), ((5, -15, -5), (-16, 10, -14)), ((-2, -5, 3), (7, 9, 14)), ((5, 5, -4), (-9, -13, -11)), ((-2, 16, 3), (11, 14, 8)), ((7, 9, 8), (38, 22, 25))]
    made = []
    for n, (bm, (move, turn)) in enumerate(zip(pieces, spread)):
        print("SCRAPS dropped from piece", n + 1, drop_scraps(bm), "vertices")
        c = sum((v.co for v in bm.verts), Vector()) / max(len(bm.verts), 1)
        bmesh.ops.translate(bm, verts=bm.verts, vec=-c)
        cloud = bmesh.new()
        for v in list(bm.verts)[::23]:
            cloud.verts.new(v.co)
        hull = bmesh.ops.convex_hull(cloud, input=cloud.verts)
        bmesh.ops.delete(cloud, geom=[g for g in hull["geom_interior"] if isinstance(g, bmesh.types.BMVert)], context="VERTS")
        ob = finish(bm, f"Piece_{n + 1:02d}", top, Matrix.Translation(c + Vector(move)) @ Matrix.Rotation(math.radians(turn[2]), 4, "Z") @ Matrix.Rotation(math.radians(turn[1]), 4, "Y") @ Matrix.Rotation(math.radians(turn[0]), 4, "X"))
        for f in cloud.faces:
            f.material_index = kit.NONE
        col = finish(cloud, f"Collision_Piece_{n + 1:02d}", ob)
        bpy.context.view_layer.objects.active = col
        dec = col.modifiers.new("Fewer", "DECIMATE")
        dec.ratio = min(1, 120 / max(len(col.data.polygons), 1))
        bpy.ops.object.modifier_apply(modifier="Fewer")
        col.hide_render, col.display_type = True, "WIRE"
        made.append(ob)
    export(top, os.path.join("damage", "second_memory_wreck.glb"))
    print("WRECK triangles", count(made), "broken ribbon ends", len(ends), [o.name for o in made])
    cam = sky((-.10, .80, -.62))
    shoot("32_wreck", cam, made, (.90, -.70, .42), margin=.94)


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    materials()


# ================================================================ derelict: a one-ribbon ship from many generations ago
def derelict():
    fresh()
    top = empty("FirstDraft")
    CORE = Hull([(-31, 1.6, 1.6), (-30, 2.9, 2.9), (-26, 4.2, 4.2), (-14, 4.7, 4.7), (8, 4.7, 4.7), (18, 4.3, 4.3), (24, 3.4, 3.4), (26, 2.6, 2.6)], 2.4, 3)
    bm = bmesh.new()

    def paint(y, a):
        if y < -29.5 or 24.2 < y:
            return COPPER
        return OLD if math.sin(a) > .45 else FADED
    CORE.mesh(bm, 40, paint, (-24, -17, -10, -3, 4, 11, 18), .975, .10)
    hull = finish(bm, "FirstDraft_Hull", top)
    for c, size in (((0, -5.5, 0), (7.0, 17.0, 4.0)), ((4.6, -9.0, -.45), (4.0, 2.4, 3.1))):       # a hall inside, and the one way in
        bpy.context.view_layer.update()
        boolean(hull, cutter(c, size, HULL))
    bm = bmesh.new()                                   # the hall: shelves half emptied, desks, a fallen beam
    rnd = random.Random(3)
    box(bm, I, (0, -5.5, -1.95), (6.9, 16.9, .10), SEAM)
    for e in (-1, 1):
        for k in range(6):
            y = -12.6 + k * 2.8
            if e > 0 and abs(y + 9) < 2.4:
                continue
            for z in (-1.5, -.7, .1, .9):
                box(bm, I, (e * 3.2, y, z), (.5, 2.5, .05), COPPER)
                for j in range(8):
                    if rnd.random() < .45:
                        box(bm, Matrix.Translation((e * 3.2, y - 1.1 + j * .3, z + .30)) @ Matrix.Rotation(rnd.uniform(-.3, .3), 4, "X"), (0, 0, 0), (.3, .16, .5), rnd.choice((OLD, FADED, SCORCH)))
            for yy in (-1.28, 1.28):
                box(bm, I, (e * 3.2, y + yy, -.3), (.5, .06, 3.2), FADED)
    for y in (-10.5, -7, -3.5, 0):
        box(bm, Matrix.Translation((-.6, y, -1.45)) @ Matrix.Rotation(rnd.uniform(-.4, .4), 4, "Z"), (0, 0, 0), (1.6, .8, .9), FADED, .05)
    beam(bm, I, (-2.8, -2, 1.9), (1.6, .8, -1.8), .30, FRAME)
    for k in range(5):
        box(bm, I, (0, -12.5 + k * 3.5, 1.93), (6.8, .25, .16), FRAME)
        box(bm, I, (0, -11 + k * 3.5, 1.94), (.4, 1.6, .08), LILAC if k == 1 else DEAD)
    for z, y in ((1.24, -9), (-2.04, -9)):             # door frame, its leaf hanging loose outside
        box(bm, I, (4.72, y, z), (.5, 2.9, .28), COPPER, .04)
    for y in (-10.34, -7.66):
        box(bm, I, (4.72, y, -.4), (.5, .28, 3.5), COPPER, .04)
    box(bm, Matrix.Translation((5.9, -6.92, -.55)) @ Matrix.Rotation(math.radians(-58), 4, "Z") @ Matrix.Rotation(math.radians(5), 4, "X"), (0, 0, 0), (.16, 2.3, 3.0), OLD, .04)
    for z, bend in ((.55, .0), (-1.35, .18)):          # bent hinge arms still hold it to the post
        beam(bm, I, (4.86, -7.62, z), (5.12, -7.78 + bend, z - .05), .13, FRAME)
        beam(bm, I, (5.12, -7.78 + bend, z - .05), (5.28, -7.36, z - .10), .13, FRAME)
    finish(bm, "FirstDraft_Hall", top)
    bm = bmesh.new()                                   # one ribbon, one turn; a long stretch of it has torn away
    STEPS, gone = 64, range(39, 48)
    prev = None
    for k in range(STEPS + 1):
        u = k / STEPS
        a, y = .9 + 2 * math.pi * 1.15 * u, -24 + 44 * u
        n = Vector((math.cos(a), 0, math.sin(a)))
        t = (Vector((-math.sin(a), 0, math.cos(a))) * 9.2 * 2 * math.pi * 1.15 + Vector((0, 44, 0))).normalized()
        b = t.cross(n)
        fade = min(1, min(u, 1 - u) * 7)
        c, hw = n * (4.6 + 4.6 * fade) + Vector((0, y, 0)), 1.6 + 1.5 * fade
        jag = [torn(Vector((x, k * .7, 0)), 8, 1.6) if k in (38, 48) else 0 for x in range(8)]
        ring = None
        if k not in gone:
            ring = [bm.verts.new(c + b * (x * hw) + n * v + t * j) for (x, v), j in zip(((-1, -.6), (-.85, -1.05), (.85, -1.05), (1, -.6), (1, .6), (.85, 1.05), (-.85, 1.05), (-1, .6)), jag)]
            if prev:
                for j in range(8):
                    m_ = (COPPER, FADED, COPPER, SEAM, COPPER, OLD, COPPER, SEAM)[j]
                    bm.faces.new((prev[j], prev[(j + 1) % 8], ring[(j + 1) % 8], ring[j])).material_index = m_
            if ring and k in (0, STEPS):                      # closed where it fairs into the core
                bm.faces.new(ring).material_index = FRAME
            if k % 2 and 6 < k < STEPS - 5 and abs(k - 43) > 6:
                lit_pane(bm, Matrix.Translation(c + b * hw) @ Matrix((n, b.cross(n), b)).transposed().to_4x4(), .7, .5, False, -.06, .05, .12)
        if k in (38, 48):
            m = Matrix.Translation(c - t * (2.6 if k == 38 else -2.6)) @ Matrix((b, n * (1 if k == 38 else -1), t * (1 if k == 38 else -1))).transposed().to_4x4()
            structure(bm, m, hw * .95, 1.0, 3.4, k)
        prev = ring
    for u in (.17, .36, .80):                          # struts that hold the ribbon off the core
        a, y = .9 + 2 * math.pi * 1.15 * u, -24 + 44 * u
        n = Vector((math.cos(a), 0, math.sin(a)))
        for d in (-1.0, 1.0):
            beam(bm, I, n * 4.2 + Vector((0, y + d, 0)), n * 8.6 + Vector((0, y + d * 1.6, 0)), .7, FADED)
    finish(bm, "FirstDraft_Ribbon", top)
    bm = bmesh.new()                                   # cold engine, a missing cover, the old collar at the bow
    port(bm, axis(0, -31.5, 0, (0, -1, 0)))
    q = Matrix.Translation((0, 25.6, 0)) @ ALONG
    lathe(bm, q, [(1.6, 0), (2.0, 1.2), (2.7, 4.4), (2.55, 4.4), (1.8, 1.3), (.3, 1.0), (.3, 0)], 28, COPPER, ring=True)
    lathe(bm, q, [(1.7, 1.0), (.9, 1.3), (.1, 1.4)], 24, DEAD)
    for deg in (60, 180):
        r = Matrix.Rotation(-math.radians(deg), 4, "Y")
        for y in (13, 18):
            beam(bm, r, (4.2, y, 0), (6.6, y + .6, 0), .5, FRAME)
        for k in range(7):
            a = math.radians(-24 + k * 8)
            box(bm, r @ Matrix.Rotation(-a, 4, "Y"), (6.8, 16, 0), (.35, 11, .92), COPPER if k % 2 else FADED, .05)
    finish(bm, "FirstDraft_Drive", top)
    marker("Port_01", top, (0, -31.5, 0), (0, -1, 0))
    door = marker("Entry_01", top, (5.4, -9.0, -.4), (1, 0, 0))
    collider("Collision_Bow", top, (0, -22, 0), (8.4, 16, 8.4))
    collider("Collision_Stern", top, (0, 14.5, 0), (9.0, 23, 9.0))
    for name, c, s in (("Roof", (0, -5.5, 3.3), (9, 17, 2.6)), ("Floor", (0, -5.5, -3.3), (9, 17, 2.6)), ("Stbd", (-4.1, -5.5, 0), (1.2, 17, 4)), ("PortFore", (4.1, -12.1, 0), (1.2, 3.8, 4)), ("PortAft", (4.1, -2.4, 0), (1.2, 10.8, 4))):
        collider("Collision_Hall_" + name, top, c, s)
    collider("Trigger_Entry_01", top, (5.6, -9, -.4), (2.4, 2.6, 3.2))
    os.makedirs(os.path.join(HERE, "space"), exist_ok=True)
    export(top, os.path.join("space", "derelict.glb"))
    seen = [o for o in top.children_recursive if o.type == "MESH" and not o.hide_render]
    print("DERELICT triangles", count(seen), "length %.1f" % (30.0 + 31.5))
    cam = sky((-.45, .70, -.5))
    top.rotation_euler = (math.radians(14), math.radians(-20), 0)
    shoot("33_derelict", cam, seen, (.95, -.70, .34))


# ================================================================ beacon: a bookmark left in space
def beacon():
    fresh()
    top = empty("BookmarkBeacon")
    bm = bmesh.new()
    lathe(bm, I, [(.15, -7.0), (.55, -6.4), (.62, -4.2), (1.15, -3.2), (1.30, -2.4), (1.30, -.9), (1.0, -.2), (.72, .1), (.72, .4)], 32, HULL)
    lathe(bm, I, [(.72, 3.6), (.72, 3.9), (1.0, 4.2), (1.0, 4.8), (.5, 5.5), (.16, 5.8), (.10, 8.4), (.03, 8.6)], 32, MOSS)
    for z, r in ((-2.3, 1.36), (-1.2, 1.36), (4.45, 1.06), (-5.2, .66)):
        lathe(bm, I, [(r - .1, z), (r, z), (r, z + .18), (r - .1, z + .18)], 32, COPPER, ring=True)
    for k in range(6):                                 # cage round the lamp
        a = math.pi * k / 3
        beam(bm, I, (.62 * math.cos(a), .62 * math.sin(a), .3), (.62 * math.cos(a), .62 * math.sin(a), 3.7), .09, COPPER)
    for k in range(16):                                # finned radiator round the waist
        a = 2 * math.pi * k / 16
        box(bm, Matrix.Rotation(a, 4, "Z"), (1.36, 0, -1.75), (.18, .06, .85), COPPER)
    m = Matrix.Translation((0, -.62, -4.9)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    box(bm, m, (0, 0, .05), (.62, .80, .14), SEAM, .03)
    box(bm, m, (0, .16, .13), (.44, .26, .04), LILAC)
    for k in range(6):
        box(bm, m, (-.175 + k * .07, -.18, .14), (.05, .10, .05), COPPER)
    for e in (-1, 1):
        beam(bm, m, (e * .46, -.45, .22), (e * .46, .45, .22), .05, COPPER)
        for y in (-.42, .42):
            beam(bm, m, (e * .46, y, -.1), (e * .46, y, .22), .04, COPPER)
    for k in range(3):
        cluster(bm, top, LOG, Matrix.Rotation(k * 2 * math.pi / 3 + .5, 3, "Z") @ Vector((1.28, 0, -.75)), Matrix.Rotation(k * 2 * math.pi / 3 + .5, 3, "Z") @ Vector((1, 0, 0)),
                [Matrix.Rotation(k * 2 * math.pi / 3 + .5, 3, "Z") @ Vector(v) for v in ((.3, 1, 0), (.3, -1, 0), (.3, 0, 1), (.3, 0, -1))], .32)
    finish(bm, "Beacon_Body", top)
    bm = bmesh.new()
    lathe(bm, I, [(.05, -1.6), (.34, -1.4), (.34, 1.4), (.05, 1.6)], 24, LILAC)
    lamp = finish(bm, "Beacon_Lamp", top, Matrix.Translation((0, 0, 2.0)))
    lamp.scale = (.35, .35, .5)
    animate(lamp, "scale", [(0, Vector((.35, .35, .5))), (12, Vector((1, 1, 1))), (34, Vector((.35, .35, .5))), (46, Vector((.8, .8, .9))), (62, Vector((.35, .35, .5))), (120, Vector((.35, .35, .5)))], "Beacon_Pulse")
    for k in range(3):                                 # three long leaves that open and close with the light
        q = Matrix.Rotation(k * 2 * math.pi / 3, 4, "Z") @ Matrix.Translation((1.05, 0, .1))
        bm = bmesh.new()
        prof = [(-.55, 0), (-.95, 1.6), (-.85, 3.6), (-.35, 5.0), (.35, 5.0), (.85, 3.6), (.95, 1.6), (.55, 0)]
        a, b = ([bm.verts.new((x0 + .10 * (1 - (y / .95) ** 2), y, z)) for y, z in prof] for x0 in (0, .12))
        for j in range(8):
            bm.faces.new((a[j], a[(j + 1) % 8], b[(j + 1) % 8], b[j])).material_index = COPPER
        bm.faces.new(a).material_index = COPPER
        bm.faces.new(b).material_index = MOSS
        for z in (1.2, 2.4, 3.6):
            box(bm, I, (.20, 0, z), (.10, 1.5, .12), COPPER)
        box(bm, I, (-.02, 0, 2.4), (.05, .10, 4.0), LILAC)
        lathe(bm, axis(0, -.6, 0, (0, 1, 0)), [(.12, 0), (.12, 1.2)], 14, FRAME)
        leaf = finish(bm, f"Beacon_Leaf_{k + 1}", top, q)
        leaf.rotation_mode = "QUATERNION"
        turn = lambda d: (q @ Matrix.Rotation(math.radians(d), 4, "Y")).to_quaternion()
        leaf.rotation_quaternion = turn(24)
        animate(leaf, "rotation_quaternion", [(0, turn(24)), (14, turn(44)), (40, turn(26)), (50, turn(34)), (70, turn(24)), (120, turn(24))], "Beacon_Pulse")
    marker("Interact_01", top, (0, -1.7, -4.9), (0, 1, 0))
    collider("Collision_Beacon", top, (0, 0, .8), (2.8, 2.8, 15.4))
    export(top, os.path.join("space", "beacon.glb"))
    seen = [o for o in top.children_recursive if o.type == "MESH" and not o.hide_render]
    print("BEACON triangles", count(seen), "height 15.6 m")
    bpy.context.scene.frame_set(14)
    cam = sky((-.5, .7, -.4))
    shoot("34_beacon", cam, seen, (.7, -1, .22), margin=.82)


LOG = []


# ================================================================ satellites: one reads the lakes, one carries letters
def satellites():
    fresh()
    a = empty("LakeReader")
    bm = bmesh.new()                                   # looks down -Z
    lathe(bm, I, [(1.1, -1.6), (1.45, -1.3), (1.45, 1.2), (1.1, 1.7), (.4, 1.9)], 32, HULL)
    lathe(bm, I, [(1.0, -4.2), (1.18, -4.2), (1.18, -1.5), (1.0, -1.5)], 32, MOSS, ring=True)
    lathe(bm, I, [(.96, -2.3), (.5, -2.1), (.05, -2.05)], 28, GLASS)
    for z in (-4.15, -2.9, -1.35, 1.05):
        r = 1.24 if z < -1.5 else 1.5
        lathe(bm, I, [(r - .1, z), (r, z), (r, z + .16), (r - .1, z + .16)], 32, COPPER, ring=True)
    for k in range(20):
        t = 2 * math.pi * k / 20
        box(bm, Matrix.Rotation(t, 4, "Z"), (1.55, 0, 0), (.26, .05, 1.5), COPPER)
    for k in range(2):
        s = 1 if k else -1
        beam(bm, I, (s * 1.3, 0, .9), (s * 3.1, 0, 1.3), .16, FRAME)
        lathe(bm, axis(s * 3.3, 0, 1.75, (0, 0, -1)), [(.2, 0), (.62, .3), (.70, .95), (.56, .95), (.48, .4), (.1, .3)], 22, HULL, ring=True)
        lathe(bm, axis(s * 3.3, 0, 1.4, (0, 0, -1)), [(.45, 0), (.1, .12)], 18, LILAC)
    lathe(bm, Matrix.Translation((0, 0, 1.9)), [(.12, 0), (.08, 2.6), (.02, 2.7)], 10, FRAME)
    box(bm, I, (0, 0, 4.6), (.14, .14, .14), LAMP)
    shield_emitter(bm, axis(0, -1.44, .55, (0, -1, 0)), .3)
    finish(bm, "LakeReader_Body", a)
    marker("Sensor", a, (0, 0, -4.3), (0, 0, -1))
    marker("Interact_01", a, (0, -2.4, .2), (0, 1, 0))
    collider("Collision_LakeReader", a, (0, 0, -.4), (3.4, 3.4, 7.8))
    export(a, os.path.join("space", "satellite_a.glb"))
    b = empty("LetterCarrier")
    bm = bmesh.new()                                   # a long keel, a shaped dish and a turning ring of small relays
    lathe(bm, ALONG, [(.5, -6.5), (.8, -6.0), (.8, -2.0), (1.25, -1.4), (1.25, 1.6), (.8, 2.2), (.8, 5.6), (.45, 6.2)], 28, HULL)
    for y in (-5.6, -2.3, -1.2, 1.4, 5.0):
        lathe(bm, ALONG @ Matrix.Translation((0, 0, y)), [(.7, 0), (.9 if abs(y) > 2 else 1.33, 0), (.9 if abs(y) > 2 else 1.33, .2), (.7, .2)], 28, COPPER, ring=True)
    dish = Matrix.Translation((0, -6.4, 0)) @ ALONG @ Matrix.Rotation(math.pi, 4, "X")
    prof = [(.25 + 3.4 * k / 9, .12 * (k * .55) ** 1.75) for k in range(10)]
    lathe(bm, dish, prof + [(r, z - .14) for r, z in reversed(prof)], 40, MOSS, ring=True)
    lathe(bm, dish, [(3.55, prof[-1][1] - .2), (3.75, prof[-1][1] - .2), (3.75, prof[-1][1] + .06), (3.55, prof[-1][1] + .06)], 40, COPPER, ring=True)
    for k in range(3):
        t = 2 * math.pi * k / 3
        beam(bm, dish, (3.2 * math.cos(t), 3.2 * math.sin(t), 1.6), (.2 * math.cos(t), .2 * math.sin(t), 3.4), .10, FRAME)
    lathe(bm, dish, [(.32, 3.2), (.32, 3.8), (.1, 4.0)], 16, LILAC)
    for k in range(9):
        for s in (-1, 1):
            box(bm, I, (s * .95, 2.7 + k * .3, 0), (.5, .07, 1.2), COPPER)
    finish(bm, "LetterCarrier_Body", b)
    bm = bmesh.new()
    lathe(bm, ALONG, [(3.0, -.22), (3.35, -.22), (3.35, .22), (3.0, .22)], 48, HULL, ring=True)
    for k in range(6):
        r = Matrix.Rotation(math.pi * k / 3, 4, "Y")
        beam(bm, r, (1.2, 0, 0), (3.1, 0, 0), .18, FRAME)
        lathe(bm, r @ axis(3.35, 0, 0, (1, 0, 0)), [(.42, 0), (.55, .25), (.55, .75), (.3, 1.0)], 18, MOSS)
        lathe(bm, r @ axis(4.3, 0, 0, (1, 0, 0)), [(.26, 0), (.08, .16)], 14, LILAC)
    ring = finish(bm, "LetterCarrier_Ring", b)
    ring.rotation_mode = "XYZ"
    animate(ring, "rotation_euler", [(0, Vector((0, 0, 0))), (300, Vector((0, math.pi / 3, 0)))], "Idle_Ring", "LINEAR")
    marker("Interact_01", b, (0, 3.4, 1.9), (0, 0, -1))
    collider("Collision_LetterCarrier", b, (0, 0, 0), (2.6, 13, 2.6))
    collider("Collision_LetterCarrier_Ring", ring, (0, 0, 0), (9, .9, 9))
    collider("Collision_LetterCarrier_Dish", b, (0, -7.4, 0), (7.4, 2.6, 7.4))
    export(b, os.path.join("space", "satellite_b.glb"))
    for name, t in (("LAKE READER", a), ("LETTER CARRIER", b)):
        print(name, "triangles", count(t.children_recursive))
    a.location, a.rotation_euler = (-8.6, -1, .4), (math.radians(-16), math.radians(14), 0)
    b.location, b.rotation_euler = (5.0, 2, 0), (0, math.radians(8), math.radians(-34))
    seen = [o for t in (a, b) for o in t.children_recursive if o.type == "MESH" and not o.hide_render]
    cam = sky((-.5, .7, -.45))
    shoot("35_satellites", cam, seen, (.25, -1, .30), margin=.86)


# ================================================================ a look inside the crew airlock, with someone about to leave
def airlock():
    root = ship_scene()
    door = bpy.data.objects["Airlock_01"].matrix_world.copy()
    x, out, up = door.to_3x3().col[0].normalized(), -door.to_3x3().col[1].normalized(), door.to_3x3().col[2].normalized()
    for o in root.children_recursive:
        for t in (o.animation_data.nla_tracks if o.animation_data else ()):
            t.mute = t.name not in ("Airlock_01_Inner_Open",)
    bpy.context.scene.frame_set(20)
    with bpy.data.libraries.load(os.path.join(HERE, "lorune_eva.blend")) as (src, dst):
        dst.objects = ["LoruneEVA", "LoruneEVARig"]
        dst.actions = ["Suit_Stand"] if "Suit_Stand" in src.actions else [next(a for a in src.actions if a.startswith("EVA_Walk"))]
    rig = next(o for o in dst.objects if o.type == "ARMATURE")
    for o in dst.objects:
        bpy.context.collection.objects.link(o)
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    rig.animation_data.action = dst.actions[0]
    rig.animation_data.action_slot = dst.actions[0].slots[0]
    at = door.translation - out * 1.95 - up * 1.055 - x * .05
    rig.matrix_world = Matrix.Translation(at) @ Matrix((x, -out, up)).transposed().to_4x4()
    cam = sky()
    for place, energy, color, size in ((door.translation - out * 1.7 + up * 1.2, 26, (1, .86, .70), .9), (door.translation - out * 3.6 + up * 1.2, 16, (.86, .78, 1), .7), (door.translation - out * .7 + up * .5, 9, (.8, .8, 1), .5)):
        d = bpy.data.lights.new("Lock lamp", "AREA")
        d.energy, d.color, d.size = energy, color, size
        o = link(bpy.data.objects.new("Lock lamp", d))
        o.location = place
        o.rotation_euler = (-up if energy > 10 else -out).to_track_quat("-Z", "Y").to_euler()
    eye, target = door.translation - out * .52 + up * .95 + x * .42, door.translation - out * 3.0 - up * .22 - x * .10
    b = (eye - target).normalized()
    s = up.cross(b).normalized()
    cam.matrix_world = Matrix.Translation(eye) @ Matrix((s, b.cross(s), b)).transposed().to_4x4()
    cam.data.lens, cam.data.clip_start = 15, .02
    bpy.context.scene.render.filepath = os.path.join(HERE, "renders", "28_airlock_inside.png")
    bpy.ops.render.render(write_still=True)


for name in WANT:
    globals()[name]()
print("BUILD OK")
