"""Shared mesh, material, docking and export helpers for the Foregone Conclusion asset set (the Provident Mandate).

Imported by the build_*.py scripts beside it. Units are metres. The mesh, docking, clip and export helpers follow the
method worked out in oathkeepers-anvil/kit.py; the palette, shell surfaces, fittings and energy are this culture's own.
"""
import json
import math
import os
import random
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 30
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
rng = random.Random(7)

GRAPH, SLATE, STEEL, VIOLET, PALE, SOOT, WINDOW, GLOW, CORE, RED, GREEN, HIDDEN, SHELL, INDIGO = range(14)
SIGNAL = (.50, 1.0, .02)          # the Mandate's drive light: sharp yellow-green, greener than sodium
MATS = []


def material(name, color, metallic=0.0, rough=0.5, glow=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*(c * (.25 if glow else 1) for c in color), 1)     # lamps keep their colour in sunlight
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m


def start():
    """Empty scene plus the shared palette."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.render.fps = FPS
    MATS[:] = [material("Matte graphite", (.034, .036, .040), .30, .52),
               material("Graphite plate", (.078, .082, .090), .30, .48),
               material("Bare steel", (.330, .345, .365), .92, .34),
               material("Violet shell", (.024, .007, .046), .40, .30),
               material("Pale issue mark", (.420, .450, .380), .10, .50),
               material("Seam black", (.010, .010, .012), .2, .55),
               material("Cabin light", (1.0, .72, .42), 0, .5, 2.0),
               material("Radiator glow", SIGNAL, 0, .5, .55),
               material("Signature light", SIGNAL, 0, .5, 1.9),
               material("Running light red", (1.0, .02, .02), 0, .5, 3.0),
               material("Running light green", (.02, 1.0, .10), 0, .5, 3.0),
               material("Helper (invisible)", (.8, .2, .1)),
               material("Blue-black shell", (.006, .012, .036), .40, .27),
               material("Indigo shell", (.012, .010, .046), .40, .28)]
    for i, tint in ((SHELL, (.30, .60, 1.0)), (INDIGO, (.45, .45, 1.0)), (VIOLET, (.75, .35, 1.0))):      # a clear lacquer gives the shell its depth
        b = MATS[i].node_tree.nodes["Principled BSDF"]
        b.inputs["Coat Weight"].default_value, b.inputs["Coat Roughness"].default_value = .7, .12
        b.inputs["Specular Tint"].default_value = (*tint, 1)
    MATS[HIDDEN].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0
    MATS[HIDDEN].surface_render_method = "BLENDED"
    return bpy.context.scene


# ---------------------------------------------------------------- energy: force fields and shields
def flow(h, w, scale, seed, power=1.4):
    """Seamless noise, zero mean and unit spread."""
    fy, fx = np.meshgrid(np.fft.fftfreq(h) * h, np.fft.fftfreq(w) * w, indexing="ij")
    f = np.hypot(fy, fx)
    amp = np.where(f > 0, 1 / (1 + (f / scale) ** 2) ** power, 0)
    q = np.fft.ifft2(amp * np.exp(2j * np.pi * np.random.default_rng(seed).random((h, w)))).real
    return (q - q.mean()) / q.std()


def heat(h, w, seed, scale=5, churn=.06):
    """Rolling billows of heat, 0 to 1, seamless both ways: noise folded through its own currents."""
    iy, ix = np.meshgrid(np.arange(h), np.arange(w), indexing="ij")
    for k in range(2):
        dy, dx = flow(h, w, scale * (.7 + k), seed + k, 2), flow(h, w, scale * (.7 + k), seed + 9 + k, 2)
        iy, ix = (iy + dy * h * churn / (k + 1)).astype(int) % h, (ix + dx * w * churn / (k + 1)).astype(int) % w
    broad, fine = flow(h, w, scale, seed + 20, 1.6)[iy, ix], flow(h, w, scale * 3, seed + 21)[iy, ix]
    body = np.clip(.42 + .30 * broad, 0, 1)
    return body ** 2 * np.clip(.62 + .30 * fine, 0, 1) + .30 * np.exp(-(fine / .16) ** 2) * body ** 2


def energy(name, alpha, glow):
    """Energy material whose colour runs from soft yellow-green to sharp yellow-green as its opacity rises."""
    a = np.clip(alpha, 0, 1).astype(np.float32)
    px = np.empty((*a.shape, 4), np.float32)
    q = np.clip(a * 1.6, 0, 1)
    px[..., 0], px[..., 1], px[..., 2], px[..., 3] = .42 + .30 * q ** 1.4, .80 + .20 * q, .02 + .10 * q ** 3, a
    img = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    m = material(name, (1, 1, 1), 0, .6, glow)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    m.surface_render_method = "BLENDED"
    MATS.append(m)
    return len(MATS) - 1


def bay_glass():
    m = material("Armoured glass", (.02, .02, .022), 0, .12)
    m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .22
    m.surface_render_method = "BLENDED"
    MATS.append(m)
    return len(MATS) - 1


def bay_field(name, corners, parent, mat):
    """Force field over a bay mouth. corners run round the opening; UVs fill 0 to 1 so the game can scroll it."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    f = bm.faces.new([bm.verts.new(p) for p in corners])
    f.material_index = mat
    for loop, q in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv].uv = q
    return finish(bm, name, parent)


def field_texture():
    gy, gx = np.meshgrid(np.linspace(0, 1, 256), np.linspace(0, 1, 512), indexing="ij")
    rim = np.minimum(np.minimum(gx, 1 - gx) * 14, np.minimum(gy, 1 - gy) * 8)
    return energy("Force field", .015 + .07 * heat(256, 512, 70, 6) + .50 * np.exp(-rim / .16), 1.5)


# ---------------------------------------------------------------- mesh primitives
def skin(bm, loops, mats, caps=(None, None), smooth=False):
    """Joins equal-length vertex loops into a closed solid, facing outward."""
    vs = [[bm.verts.new(p) for p in lp] for lp in loops]
    n, faces = len(vs[0]), []
    seq = list(mats) if isinstance(mats, (list, tuple)) else [mats] * (len(vs) - 1)
    for i in range(len(vs) - 1):
        a, b = vs[i], vs[i + 1]
        for k in range(n):
            f = bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
            f.material_index, f.smooth = seq[i], smooth
            faces.append(f)
    for lp, m in ((vs[0][::-1], caps[0] if caps[0] is not None else seq[0]),
                  (vs[-1], caps[1] if caps[1] is not None else seq[-1])):
        f = bm.faces.new(lp)
        f.material_index = m
        faces.append(f)
    o, vol = vs[0][0].co.copy(), 0
    for f in faces:
        c = [v.co - o for v in f.verts]
        vol += sum(c[0].dot(c[j].cross(c[j + 1])) for j in range(1, len(c) - 1))
    if vol < 0:
        for f in faces:
            f.normal_flip()
    return faces


def block(bm, xs, ys, zs, mat, cham=.25, taper=(0, 0, 0)):
    """Chamfered box. taper draws the top in by (sides, front, back)."""
    (x0, x1), (y0, y1), (z0, z1) = sorted(xs), sorted(ys), sorted(zs)
    tx, tf, tb = taper
    lo = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)]
    hi = [(x0 + tx, y0 + tf, z1), (x1 - tx, y0 + tf, z1), (x1 - tx, y1 - tb, z1), (x0 + tx, y1 - tb, z1)]
    faces = skin(bm, [[Vector(p) for p in lo], [Vector(p) for p in hi]], mat)
    if cham:
        bmesh.ops.bevel(bm, geom=list({e for f in faces for e in f.edges}), offset=cham, segments=1,
                        affect="EDGES", clamp_overlap=True)


def frame(origin, n, v):
    """Surface frame: local X along the wall, Y up the wall, Z out of it."""
    n, v = Vector(n).normalized(), Vector(v).normalized()
    u = v.cross(n).normalized()
    v = n.cross(u)
    m = Matrix((u, v, n)).transposed().to_4x4()
    m.translation = Vector(origin)
    return m


def plate(bm, fr, u, v, w, h, t, mat, inset=.06, base=-.1, rot=0):
    """Slab with sloped edges standing on a surface frame."""
    m = fr @ Matrix.Translation((u, v, 0)) @ Matrix.Rotation(rot, 4, "Z")
    inset = min(inset, w * .3, h * .3)
    shoulder = t - inset * .8
    if shoulder <= base:
        shoulder = (t + base) / 2
    lps = []
    for i, z in ((0, base), (0, shoulder), (inset, t)):
        a, b = w / 2 - i, h / 2 - i
        lps.append([m @ Vector(p) for p in ((-a, -b, z), (a, -b, z), (a, b, z), (-a, b, z))])
    skin(bm, lps, mat)


def turned(bm, fr, profile, mats, seg=12, smooth=False, caps=(None, None)):
    """Solid of revolution about the frame's outward axis, from (radius, height) pairs."""
    lps = [[fr @ Vector((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z))
            for k in range(seg)] for r, z in profile]
    skin(bm, lps, mats, caps, smooth)


def rod(bm, a, b, r, mat, seg=10):
    a, b = Vector(a), Vector(b)
    d = b - a
    turned(bm, frame(a, d, X if abs(d.normalized().x) < .8 else Z), [(r, 0), (r, d.length)], mat, seg)


def strut(bm, a, b, r, seg=12):
    """Load brace with a sleeve, threaded collars and end clevises."""
    a, b = Vector(a), Vector(b)
    d = b - a
    L = d.length
    fr = frame(a, d, Z if abs(d.normalized().z) < .8 else X)
    turned(bm, fr, [(r * .72, 0), (r * .72, L)], STEEL, seg)
    turned(bm, fr, [(r, L * .16), (r, L * .60)], SLATE, seg)
    for q in (.15, .60):
        turned(bm, fr, [(r * 1.25, L * q - .22), (r * 1.25, L * q + .22)], PALE, seg)
    for q in (0, L):
        turned(bm, fr, [(r * 1.1, q - .5), (r * 1.1, q + .5)], GRAPH, 8)


def octagon(cx, hw, z0, z1, cut, y):
    return [Vector((cx + px, y, pz)) for px, pz in
            ((-hw + cut, z0), (hw - cut, z0), (hw, z0 + cut), (hw, z1 - cut), (hw - cut, z1), (-hw + cut, z1), (-hw, z1 - cut), (-hw, z0 + cut))]


# ---------------------------------------------------------------- fittings
def windows(bm, fr, u, v, count, pitch=1.4, w=.90, h=.48, lit=.8):
    """Thick panes set back between proud armour bars."""
    span = count * pitch + .1
    plate(bm, fr, u, v, span, h + .5, .05, SOOT, .02)
    for i in range(count):
        plate(bm, fr, u + (i - (count - 1) / 2) * pitch, v, w, h, .09, WINDOW if rng.random() < lit else GRAPH, .02, base=0)
    for q in (-1, 1):
        plate(bm, fr, u, v + q * (h / 2 + .17), span + .2, .24, .24, SLATE, .07, base=0)
    for i in range(count + 1):
        plate(bm, fr, u + (i - count / 2) * pitch, v, pitch - w - .1, h + .2, .20, SLATE, .06, base=0)


def rail(bm, fr, u, v, length, upright=False):
    """Handrail on two standoffs."""
    a, b = (.07, length) if upright else (length, .07)
    plate(bm, fr, u, v, a, b, .30, PALE, .01, base=.23)
    for q in (-.45, .45):
        plate(bm, fr, u + (0 if upright else q * length), v + (q * length if upright else 0), .07, .07, .24, PALE, .01)


def hatch(bm, fr, u, v):
    """Pressure hatch, two metres tall, with grab rails either side."""
    plate(bm, fr, u, v, 1.6, 2.4, .16, STEEL, .08)
    plate(bm, fr, u, v, 1.1, 1.95, .24, SLATE, .06, base=0)
    plate(bm, fr, u, v + .5, .42, .22, .30, WINDOW, .03, base=0)
    plate(bm, fr, u + .32, v - .2, .12, .5, .34, PALE, .03, base=0)
    for s in (-1, 1):
        rail(bm, fr, u + s * 1.02, v, 1.7, True)


def vent(bm, fr, u, v, w, h, along=False):
    """Radiator bank: dim hot surface behind a row of fins."""
    plate(bm, fr, u, v, w, h, .20, GRAPH, .1)
    plate(bm, fr, u, v, w - .5, h - .5, .24, GLOW, .02, base=0)
    span = (w if along else h) - .5
    n = max(2, round(span / .62))
    for i in range(n):
        q = -span / 2 + (i + .5) * span / n
        plate(bm, fr, u + (q if along else 0), v + (0 if along else q), .30 if along else w - .4, h - .4 if along else .30,
              .46, GRAPH, .07, base=0)


def rcs(bm, fr, u, v, k=1.0, marks=None, skip=()):
    """Four-nozzle attitude thruster cluster. marks collects (exit point, exhaust direction) per nozzle."""
    plate(bm, fr, u, v, 2.0 * k, 2.0 * k, .5 * k, STEEL, .22 * k)
    for a in range(4):
        if a in skip:
            continue
        t = a * math.pi / 2
        d = Vector((math.cos(t), math.sin(t), 0))
        m = fr @ frame(Vector((u, v, .42 * k)) + d * .55 * k, d * .75 + Z * .66, Vector((-d.y, d.x, 0)))
        turned(bm, m, [(.16 * k, -.1 * k), (.20 * k, .25 * k), (.34 * k, .62 * k), (.27 * k, .62 * k), (.13 * k, .3 * k)],
               [GRAPH, GRAPH, PALE, SOOT], 10, caps=(GRAPH, SOOT))
        if marks is not None:
            marks.append((m @ Vector((0, 0, .62 * k)), (m.to_3x3() @ Z).normalized()))


COLLAR = .45                                                                  # height of the mating face above the frame


def docking_port(bm, fr, reach=0.0, flare=1.75, lean=0):
    """The shared docking collar: 2.4 m outside, 1.6 m clear, 12 bolts; optionally on a trunk. Mating face at reach + COLLAR."""
    m = fr
    if reach:
        turned(bm, m, [(1.5, -.1), (1.5, reach + .05)], SLATE, 24)
        for q in (.3, .7):
            turned(bm, m, [(1.62, reach * q - .12), (1.62, reach * q + .12)], STEEL, 24)
        m = m @ Matrix.Translation((0, 0, reach))
    turned(bm, m, [(flare, -.3), (flare, .10), (1.42, .22), (1.2, .24), (1.2, COLLAR), (.8, COLLAR), (.8, .08)],
           [SLATE, VIOLET, SLATE, PALE, PALE, SOOT], 24, caps=(GRAPH, GRAPH))
    turned(bm, m, [(.55, .05), (.55, .16), (.42, .22)], STEEL, 16)
    for k in range(12):
        a = 2 * math.pi * (k + .5) / 12
        turned(bm, m @ Matrix.Translation((math.cos(a), math.sin(a), COLLAR - .02)), [(.075, 0), (.075, .07)], STEEL, 6)


def running_light(bm, fr, u, v, mat):
    plate(bm, fr, u, v, .62, .62, .16, GRAPH, .08)
    plate(bm, fr, u, v, .30, .30, .32, mat, .08, base=0)


def shield_emitter(bm, fr, r=1.3):
    """Flush field node: signal lens in a stepped ring."""
    turned(bm, fr, [(r * 1.3, -.4), (r * 1.3, .14), (r * 1.1, .26), (r * .95, .26), (r * .86, .10)], [SLATE, SLATE, PALE, SOOT], 20, caps=(GRAPH, SOOT))
    turned(bm, fr, [(r * .55, 0), (r * .55, .18), (r * .3, .28)], CORE, 12)


def plating(bm, fr, u0, u1, v0, v1, cols, rows, t=.14, gap=.16, mats=(GRAPH, GRAPH, SLATE, SLATE, STEEL)):
    """Armour courses with staggered butt joints."""
    dv = (v1 - v0) / rows
    for r in range(rows):
        edges = [u0 + (u1 - u0) * i / cols for i in range(cols + 1)]
        if r % 2:
            edges = [u0] + [e + (u1 - u0) / cols / 2 for e in edges[:-1]] + [u1]
        for a, b in zip(edges, edges[1:]):
            plate(bm, fr, (a + b) / 2, v0 + (r + .5) * dv, b - a - gap, dv - gap, t * rng.uniform(.8, 1.25), rng.choice(mats), .07)


# ---------------------------------------------------------------- objects
def finish(bm, name, parent):
    used = sorted({f.material_index for f in bm.faces})
    for f in bm.faces:
        f.material_index = used.index(f.material_index)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for i in used:
        me.materials.append(MATS[i])
    me.set_sharp_from_angle(angle=math.radians(28))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    return ob


def empty(name, size, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size = size
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    ob.location, ob.rotation_euler = loc, rot
    return ob


def helper_hull(name, loops, parent):
    """Invisible convex solid for collisions and triggers; coordinates are in the parent's space."""
    bm = bmesh.new()
    skin(bm, loops, HIDDEN)
    ob = finish(bm, name, parent)
    ob.hide_render = True
    ob.display_type = "WIRE"
    return ob


def helper_box(name, xs, ys, zs, parent):
    (x0, x1), (y0, y1), (z0, z1) = sorted(xs), sorted(ys), sorted(zs)
    return helper_hull(name, [[Vector((x0, y0, z)), Vector((x1, y0, z)), Vector((x1, y1, z)), Vector((x0, y1, z))] for z in (z0, z1)], parent)


def is_helper(ob):
    return ob.name.startswith(("Collision_", "Trigger_"))


def dock_empties(nn, rest, approach, hold, yaw, parent):
    for tag, p in (("Rest", rest), ("Approach", approach), ("Hold", hold)):
        empty(f"Dock_{nn:02d}_{tag}", 3, parent, p, (0, 0, yaw)).empty_display_type = "ARROWS"


def nozzle_empties(prefix, marks, parent, size=1.0):
    """One empty per nozzle or muzzle, -Y along the exhaust or line of fire."""
    for i, (p, d) in enumerate(marks):
        empty(f"{prefix}_{i + 1:02d}", size, parent, p, d.to_track_quat("-Y", "Z").to_euler()).empty_display_type = "SINGLE_ARROW"


def control_check(marks, label):
    """Can non-negative thrusts give a pure push and a pure turn both ways on every axis, about the origin?"""
    import numpy as np
    size = max(p.length for p, _ in marks)
    A = np.array([[*(-d), *(p.cross(-d) / size)] for p, d in marks]).T
    step, out = 1 / np.linalg.norm(A, 2) ** 2, []
    for axis in range(6):
        for sign in (1, -1):
            b, x = np.zeros(6), np.zeros(A.shape[1])
            b[axis] = sign
            for _ in range(20000):                            # projected gradient on |Ax - b|, x >= 0
                x = np.maximum(0, x - step * A.T @ (A @ x - b))
            out.append(float(np.linalg.norm(A @ x - b)))
    print("CONTROL CHECK", label, "nozzles", len(marks), "worst residual over 12 pure motions", round(max(out), 5), "PASS" if max(out) < .01 else "FAIL")


def unwrap(objects):
    done = set()
    for ob in objects:
        if ob.type != "MESH" or ob.data.name in done:
            continue
        done.add(ob.data.name)
        if ob.data.uv_layers:                                                  # energy surfaces are mapped by hand
            continue
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002)
        bpy.ops.object.mode_set(mode="OBJECT")


def to_track(ob, name, interpolation="BEZIER"):
    """Moves the object's action to an NLA track; same-named tracks export as one clip."""
    ad = ob.animation_data
    act = ad.action
    act.name = f"{name}_{ob.name}"
    for fc in act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
    slot = ad.action_slot
    track = ad.nla_tracks.new()
    track.name = name
    st = track.strips.new(name, 1, act)
    if st.action_slot is None:
        st.action_slot = slot
    ad.action = None


def key(ob, path, frames):
    for f, value in frames:
        setattr(ob, path, value)
        ob.keyframe_insert(path, frame=f)
    setattr(ob, path, frames[0][1])                                            # every clip starts at rest, and rest is what the file stores


def solo(objects, rest, clip, f):
    """Shows one clip (or several, as a tuple) at one frame with everything else at rest.

    Reads the curves directly and keeps every track muted: switching tracks on and off leaves Blender's evaluated copy out of date.
    """
    on = clip if isinstance(clip, tuple) else (clip,)
    for ob in objects:
        if ob in rest:
            ob.location, ob.rotation_euler, ob.scale = rest[ob]
        if ob.animation_data:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = True
                if tr.name in on:
                    for fc in tr.strips[0].action.fcurves:
                        getattr(ob, fc.data_path)[fc.array_index] = fc.evaluate(min(f, tr.strips[0].frame_end))
    bpy.context.scene.frame_set(f)
    bpy.context.view_layer.update()


def rest_of(objects):
    return {o: o.matrix_basis.copy() for o in objects}


def pose(objects, rest, clips, f):
    """Like solo, for imported files, whose clips turn things by quaternion."""
    for ob in objects:
        ob.matrix_basis = rest[ob]
        if ob.animation_data:
            for tr in ob.animation_data.nla_tracks:
                tr.mute = True
                if tr.name in clips:
                    for fc in tr.strips[0].action.fcurves:
                        getattr(ob, fc.data_path)[fc.array_index] = fc.evaluate(f)
    bpy.context.view_layer.update()


def export(top, filename, **extra):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [top, *top.children_recursive]:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, filename), export_format="GLB", use_selection=True,
                              export_apply=True, export_animations=True, export_animation_mode="NLA_TRACKS",
                              export_anim_slide_to_zero=True, **extra)
    edit_glb(os.path.join(HERE, filename), plain_names)


def tri_count(top, helpers=False):
    n = 0
    for ob in top.children_recursive:
        if ob.type == "MESH" and is_helper(ob) == helpers:
            ob.data.calc_loop_triangles()
            n += len(ob.data.loop_triangles)
    return n


def trees(objects):
    return [(ob.name, BVHTree.FromPolygons([ob.matrix_world @ v.co for v in ob.data.vertices],
                                           [tuple(p.vertices) for p in ob.data.polygons])) for ob in objects if ob.type == "MESH"]


def clashes(a, b):
    return sorted({(n, m) for n, s in a for m, t in b if n != m and s.overlap(t)})


def edit_glb(path, change):
    """Runs change(json) on a .glb's description and writes the file back; the geometry is untouched."""
    with open(path, "rb") as f:
        raw = f.read()
    n = struct.unpack("<I", raw[12:16])[0]
    j = json.loads(raw[20:20 + n])
    change(j)
    text = json.dumps(j, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    rest = raw[20 + n:]
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 20 + len(text) + len(rest)) + struct.pack("<II", len(text), 0x4E4F534A) + text + rest)


def show_vertex_colour(*tops):
    """For pictures, after export: multiplies the "Soot" vertex colour into the paint, as an engine does. Uses copies of the materials."""
    copies = {}
    for ob in [o for top in tops for o in top.children_recursive if o.type == "MESH" and "Soot" in o.data.color_attributes]:
        for i, m in enumerate(ob.data.materials):
            if m.name not in copies:
                n = copies[m.name] = m.copy()
                nt, bsdf = n.node_tree, n.node_tree.nodes["Principled BSDF"]
                mix, col = nt.nodes.new("ShaderNodeMix"), nt.nodes.new("ShaderNodeVertexColor")
                mix.data_type, mix.blend_type, col.layer_name = "RGBA", "MULTIPLY", "Soot"
                mix.inputs[0].default_value = 1
                mix.inputs[6].default_value = bsdf.inputs["Base Color"].default_value
                nt.links.new(col.outputs["Color"], mix.inputs[7])
                nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
            ob.data.materials[i] = copies[m.name]


def plain_names(j):
    """Blender adds .001 to a name used elsewhere in the scene; inside one file the plain name is free again."""
    taken = {n.get("name") for n in j["nodes"]}
    for n in j["nodes"]:
        stem, dot, tail = n.get("name", "").rpartition(".")
        if dot and tail.isdigit() and len(tail) == 3 and stem not in taken:
            n["name"] = stem
            taken.add(stem)


def keep_channels(filename, wanted):
    """Drops exported animation channels for which wanted(clip name, node name) is false, so clips can be layered."""
    def change(j):
        for a in j["animations"]:
            a["channels"] = [c for c in a["channels"] if wanted(a["name"], j["nodes"][c["target"]["node"]]["name"])]
            used = sorted({c["sampler"] for c in a["channels"]})
            a["samplers"] = [a["samplers"][i] for i in used]
            for c in a["channels"]:
                c["sampler"] = used.index(c["sampler"])
    edit_glb(os.path.join(HERE, filename), change)


# ---------------------------------------------------------------- presentation, never exported
def point_along(o, toward):
    o.rotation_euler = Vector(toward).to_track_quat("-Z", "Y").to_euler()


def lamp(name, kind, energy, color, loc=None, toward=None, **kw):
    d = bpy.data.lights.new(name, kind)
    d.energy, d.color = energy, color
    for k, v in kw.items():
        setattr(d, k, v)
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    if loc is not None:
        o.location = loc
    if toward is not None:
        point_along(o, toward)
    return o


def camera_and_look(samples=48):
    scene = bpy.context.scene
    scene.use_nodes = True
    ct = scene.node_tree
    layers = next((n for n in ct.nodes if n.type == "R_LAYERS"), None) or ct.nodes.new("CompositorNodeRLayers")
    comp = next((n for n in ct.nodes if n.type == "COMPOSITE"), None) or ct.nodes.new("CompositorNodeComposite")
    glare = ct.nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    for k, val in (("Threshold", 1.2), ("Strength", .35), ("Size", .4)):
        if k in glare.inputs:
            glare.inputs[k].default_value = val
    ct.links.new(layers.outputs["Image"], glare.inputs["Image"])
    ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.data.lens, cam.data.clip_end = 60, 8000
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = samples
    scene.eevee.shadow_pool_size = "1024"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    return cam


def starfield():
    world = bpy.data.worlds.new("Space")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    new = nt.nodes.new
    coord, vor, ramp = new("ShaderNodeTexCoord"), new("ShaderNodeTexVoronoi"), new("ShaderNodeValToRGB")
    noise, haze, add = new("ShaderNodeTexNoise"), new("ShaderNodeValToRGB"), new("ShaderNodeVectorMath")
    vor.inputs["Scale"].default_value = 120
    e = ramp.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = .03, (.9, .88, .85, 1), .07, (0, 0, 0, 1)
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 1.7, 8
    e = haze.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = .38, (.006, .008, .017, 1), .72, (.020, .026, .044, 1)
    for a, b in ((coord.outputs["Generated"], vor.inputs["Vector"]), (coord.outputs["Generated"], noise.inputs["Vector"]),
                 (vor.outputs["Distance"], ramp.inputs["Fac"]), (noise.outputs["Fac"], haze.inputs["Fac"]),
                 (ramp.outputs["Color"], add.inputs[0]), (haze.outputs["Color"], add.inputs[1]),
                 (add.outputs["Vector"], nt.nodes["Background"].inputs["Color"])):
        nt.links.new(a, b)


def suns():
    """Warm key and cool rim. Returns the key light."""
    k = lamp("Key", "SUN", 7.5, (1, .90, .78), angle=math.radians(2))
    for name, toward, e, col, ang in (("Rim", (.75, -.55, -.35), 3.2, (.50, .68, 1), 2),
                                      ("Bounce", (-.1, .3, 1), 2.0, (.55, .62, .85), 40),
                                      ("Fill", (-.2, .9, -.15), 1.0, (.75, .78, 1), 40),
                                      ("Low fill", (-1, -.25, .35), 1.5, (.62, .70, .95), 50)):
        lamp(name, "SUN", e, col, toward=toward, angle=math.radians(ang))
    return k


def aim(cam, loc, target):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def shoot(out, name, size=(1600, 900)):
    r = bpy.context.scene.render
    r.resolution_x, r.resolution_y = size
    if "--draft" in sys.argv:
        r.resolution_x, r.resolution_y, bpy.context.scene.eevee.taa_render_samples = size[0] // 2, size[1] // 2, 16
    bpy.context.scene.render.filepath = os.path.join(out, name + ".png")
    bpy.ops.render.render(write_still=True)


def options(argv):
    """Command line after `--`: --only a,b (or none), --out DIR, --draft (800x450, 16 samples)."""
    a = argv[argv.index("--") + 1:] if "--" in argv else []
    only = a[a.index("--only") + 1].split(",") if "--only" in a else None
    return only, a[a.index("--out") + 1] if "--out" in a else os.path.join(HERE, "renders")
