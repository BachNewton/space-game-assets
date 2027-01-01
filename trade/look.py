"""Pictures of models in a plain studio.  python ../tools/run_blender.py look.py <out folder> [options] <file.glb> ...

    <crate.glb>+<load.glb> shows a load in its crate

    --open      moves every model to the end of its Open clip
    --person    stands a 1.8 m officer beside each
    --all       one picture of all of them in a row, with the officer, instead of one picture each
    --angle <degrees> --lift <degrees> --zoom <factor> --size <w>x<h>
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

A, out, files, flags = [], "", [], []
angle = lift = zoom = 0.0
size = ""


def opt(name, default):
    if name in A:
        i = A.index(name)
        v = A[i + 1]
        del A[i:i + 2]
        return type(default)(v)
    return default


HERE = os.path.dirname(os.path.abspath(__file__))


def studio():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE_NEXT"
    s.eevee.taa_render_samples = 48
    s.eevee.use_raytracing = True
    s.render.resolution_x, s.render.resolution_y = (int(v) for v in size.split("x"))
    s.view_settings.view_transform, s.view_settings.look = "AgX", "AgX - Medium High Contrast"
    s.view_settings.exposure = .5
    w = bpy.data.worlds.new("w")
    s.world, w.use_nodes = w, True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    co, sep, ramp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(co.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bg.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = 0, (.06, .065, .075, 1), .55, (.34, .37, .42, 1)
    for p, v in ((.78, .30), (.84, 1.9), (1, 2.2)):
        k = e.new(p)
        k.color = (v, v * .98, v * .94, 1)
    bg.inputs[1].default_value = .36


def lamp(at, to, power, width, color):
    d = bpy.data.lights.new("l", "AREA")
    d.energy, d.size, d.color = power, width, color
    o = bpy.data.objects.new("l", d)
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(o)


def bring(path, pose=None):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in old]
    for o in new:
        if o.name.startswith(("Collision", "Trigger", "Icosphere")):
            o.hide_render = True
        if o.animation_data:
            use = [t for t in o.animation_data.nla_tracks if pose and t.name.startswith(pose)]
            for t in list(o.animation_data.nla_tracks):
                t.mute = t not in use
            if not use:
                o.animation_data.action = None
                continue
            act = use[0].strips[0].action
            for t in list(o.animation_data.nla_tracks):
                t.mute = True
            o.animation_data.action = act
            if hasattr(o.animation_data, "action_slot") and act.slots:
                o.animation_data.action_slot = use[0].strips[0].action_slot
    return new


def bounds(obs):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    P = [o.evaluated_get(dg).matrix_world @ Vector(c) for o in obs if o.type == "MESH" and not o.hide_render for c in o.bound_box]
    return Vector(min(p[k] for p in P) for k in range(3)), Vector(max(p[k] for p in P) for k in range(3))


def person(x):
    obs = bring(os.path.join(HERE, "..", "common-resolve", "crew", "officer_slate.glb"), "Idle")
    top = next(o for o in obs if o.parent is None)
    place = bpy.data.objects.new("place", None)                        # her clip moves her own root
    bpy.context.collection.objects.link(place)
    top.parent, place.location = place, (x, 0, 0)
    return obs


def shoot(obs, out, name, sunk=False):
    lo, hi = bounds(obs)
    if sunk:                                                           # it goes on below the ground
        lo.z = 0
    mid, r = (lo + hi) / 2, (hi - lo).length / 2
    bpy.ops.mesh.primitive_plane_add(size=200 * r, location=(0, 0, lo.z - .0002 * r))
    m = bpy.data.materials.new("floor")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value, m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = (.11, .11, .114, 1), .75
    bpy.context.object.data.materials.append(m)
    lamp(mid + Vector((-3.0, -2.6, 3.4)) * r, mid, 170 * r * r, 1.6 * r, (1, .95, .88))
    lamp(mid + Vector((3.4, 1.8, 2.0)) * r, mid, 130 * r * r, 1.0 * r, (.80, .88, 1))
    lamp(mid + Vector((1.8, -3.6, .8)) * r, mid, 22 * r * r, 3 * r, (1, 1, 1))
    cam = bpy.data.cameras.new("c")
    c = bpy.data.objects.new("c", cam)
    bpy.context.collection.objects.link(c)
    bpy.context.scene.camera = c
    cam.lens = 60
    cam.clip_start = r * .01
    cam.clip_end = r * 500
    a, l = math.radians(angle), math.radians(lift)
    d = Vector((math.sin(a) * math.cos(l), -math.cos(a) * math.cos(l), math.sin(l)))
    w, h = bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y
    q = d.to_track_quat("Z", "Y")
    c.rotation_euler = q.to_euler()
    M = q.to_matrix().inverted()                                       # fit the corners of its box
    P = [M @ (Vector((x, y, t)) - mid) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for t in (lo.z, hi.z)]
    fx = 60 / 36
    fy = fx * w / h
    far = max(max(abs(p.x) * 2 * fx, abs(p.y) * 2 * fy) * 1.07 + p.z for p in P)
    c.location = mid + d * far / zoom
    bpy.context.scene.render.filepath = os.path.join(out, name + ".png")
    bpy.ops.render.render(write_still=True)


def main(args):
    global A, angle, lift, zoom, size
    A = list(args)
    angle, lift, zoom, size, name = opt("--angle", 28.0), opt("--lift", 26.0), opt("--zoom", 1.0), opt("--size", "800x600"), opt("--name", "all")
    flags = [a for a in A if a.startswith("--")]
    out, *files = [a for a in A if not a.startswith("--")]
    os.makedirs(out, exist_ok=True)
    files = [f for f in files if all(map(os.path.exists, f.split("+")))]
    pose = "Open" if "--open" in flags else None
    turned = lambda: bpy.context.scene.frame_set(120 if pose else 1)      # noqa: E731
    if "--all" in flags:
        studio()
        x, obs = 0, []
        for f in files:
            new = bring(f, pose)
            turned()
            lo, hi = bounds(new)
            gap = max(.12, .12 * (hi.x - lo.x))
            for o in new:
                if o.parent is None:
                    o.location.x += x - lo.x
                    o.location.z -= lo.z if lo.z < 0 else 0
            x += hi.x - lo.x + gap
            obs += new
        obs += person(x + .35)
        shoot(obs, out, name)
    else:
        for f in files:
            studio()
            box, _, load = f.partition("+")
            obs = bring(box, pose)
            turned()
            if load:
                place = next(o for o in obs if o.name.startswith("Load_01")).matrix_world.copy()
                new = bring(load)
                for o in new:
                    if o.parent is None:
                        o.matrix_world = place @ o.matrix_world
                obs += new
            if "--person" in flags:
                lo, hi = bounds(obs)
                obs += person(hi.x + .5)
            shoot(obs, out, os.path.basename(load or box)[:-4], "deposits" in f or "stake" in f)
            print("SHOT", f, flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])
