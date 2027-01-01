"""Makes every pane of glass in a room a part of its own, so that a game can draw on each one, and checks that it can be read from its seat.

In a room's build script, after solid_room.close() and before the lamps:
    import glass
    panes = glass.part(root, {"Console_Helm": "Helm", "WallFittings": lambda shows: "Wall"}, shows)
Objects named there lose the faces that are made of `material`; each connected patch of them becomes Screen_<Station>_<nn>, on the same spot, under
the same parent. Numbers run as somebody who uses the station reads: upper row first, left to right. A station with a trailing "!" has one pane and no number.
    TEXCOORD_0  as before: the sheet of pictures that the room was built with
    TEXCOORD_1  0 to 1 over the whole pane: left to right and top to bottom as the picture is read. What a game draws goes here
    extras      `shows`: what the picture is, an id of ui/instruments/instruments.json. `format`: "2D", or "3D" for a picture with depth. `width_m`, `height_m`: the pane's real size, so that circles stay round
shows(u, v) gives that id for a place on the sheet, in Blender's UVs (v 0 is the bottom). glass.on_sheet() makes it from a table of rectangles.
In room_lamps, a light from all panes of a station has  surface="Screen_Helm_*/Displays".

On a finished file, without Blender:
    python tools/glass.py <room.glb>                    every pane, from the nearest Seat_, Stand_ or Bed_: how far, how slanted, how large the smallest lettering is
And what somebody sees from there, as pictures of 1920 x 1080. Name the places that changed; without names it takes all:
    python tools/run_blender.py tools/glass.py <room.glb> to=<folder> [Seat_01 Stand_01 ...] [down=<degrees>] [turn=<degrees>] [small]
Without to= it takes no picture, and measures (with --shape) whether anything stands in front of a pane, or in the space over a table with a picture in 3D.
"""
import json
import math
import os
import re
import struct
import sys

import numpy as np

EYE = dict(Seat_=1.294, Stand_=1.72)             # height of the eyes over the marker, in meters; bridge_view.py measures the same
AHEAD = .08                                      # the eyes of somebody seated are a little in front of the marker
OVER = 1.2                                       # meters over a lying pane in 3D that stay free
BOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ui", "instruments", "instruments.json")
RIM = .035                                       # the outermost part of a pane, under the lip of its frame: a picture keeps clear of it
LETTER, LEAST = 56, 16                           # the smallest lettering in a picture's own units (ui/style.md), and the fewest minutes of arc it may cover


def instruments():
    return json.load(open(BOOK, encoding="utf-8"))["glass"]


def on_sheet(rects, size, ids):
    """shows(u, v) for a square sheet: rects {k: (x, y, width, height)} in pixels from the top left, ids {k: id}."""
    def shows(u, v):
        x, y = u * size, (1 - v) * size
        return next(ids[k] for k, (a, b, w, h) in rects.items() if a <= x <= a + w and b <= y <= b + h)
    return shows


# ================================================================ in Blender: parting the panes
def part(root, stations, shows, material="Displays"):
    import bmesh
    import bpy
    from mathutils import Vector
    bpy.context.view_layer.update()
    found = {}
    for name, station in stations.items():
        ob = bpy.data.objects[name]
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        slot = [m.name.split(".")[0] if m else "" for m in ob.data.materials].index(material)
        uv, todo = bm.loops.layers.uv[0], {f for f in bm.faces if f.material_index == slot}
        normal = [Vector(c.vector) for c in ob.data.corner_normals]
        k = 0
        for f in bm.faces:                       # the shading stays what it was
            for lo in f.loops:
                lo.index = k
                k += 1
        gone = list(todo)
        at = {}                                  # faces whose corners lie in one place belong together, joined or not
        for f in todo:
            for v in f.verts:
                at.setdefault(tuple(round(c, 5) for c in v.co), []).append(f)
        while todo:
            stack, faces = [todo.pop()], []
            while stack:
                f = stack.pop()
                faces.append(f)
                for v in f.verts:
                    for g in at[tuple(round(c, 5) for c in v.co)]:
                        if g in todo:
                            todo.remove(g)
                            stack.append(g)
            q = np.array([lo[uv].uv for f in faces for lo in f.loops])
            p = np.array([ob.matrix_world @ lo.vert.co for f in faces for lo in f.loops])
            lo_, hi = q.min(0), q.max(0)
            t = (q - lo_) / (hi - lo_)
            way = np.linalg.lstsq(np.c_[t, np.ones(len(t))], p, rcond=None)[0]                 # right and up of the picture, in the room
            id_ = shows(*((lo_ + hi) / 2))
            to = station(id_) if callable(station) else station
            found.setdefault(to, []).append(dict(ob=ob, faces=faces, t=t, n=[normal[lo.index] for f in faces for lo in f.loops], q=q, mid=p.mean(0), right=way[0], up=way[1], shows=id_, size=measure(p, t)))
        for to in found:
            for g in found[to]:
                if g["ob"] is ob and "mesh" not in g:
                    g["mesh"] = lone(bpy, g, ob.data.materials[slot])
        bmesh.ops.delete(bm, geom=gone, context="FACES")
        keep(bpy, bm, ob, normal, uv)
    made, known = [], instruments()
    for to, panes in found.items():
        right = np.sum([g["right"] for g in panes], 0)
        panes.sort(key=lambda g: -g["mid"][2])
        row, last = 0, None
        for g in panes:                          # a new row where the next pane lies clearly lower
            row += last is not None and last - g["mid"][2] > .06
            g["row"], last = row, g["mid"][2]
        panes.sort(key=lambda g: (g["row"], float(g["mid"] @ right)))
        for n, g in enumerate(panes, 1):
            name = "Screen_" + (to[:-1] if to.endswith("!") else f"{to}_{n:02d}")
            g["mesh"].name = name
            new = bpy.data.objects.new(name, g["mesh"])
            bpy.context.collection.objects.link(new)
            new.parent, new.matrix_basis, new.matrix_parent_inverse = g["ob"].parent, g["ob"].matrix_basis.copy(), g["ob"].matrix_parent_inverse.copy()
            new["shows"], new["format"], new["width_m"], new["height_m"] = g["shows"], known.get(g["shows"], {}).get("format", "2D"), *g["size"]
            made.append(new)
    bpy.context.view_layer.update()
    print(f"GLASS {len(made)} panes: " + ", ".join(f"{o.name} {o['shows']}" for o in made))
    return made


def measure(p, t):
    """Width and height in meters along the surface, also where it bends: the longest way across that the corners show."""
    out = []
    for a, b in ((0, 1), (1, 0)):
        edge = np.abs(t[:, b] - np.median(t[:, b])) < .02 if (np.abs(t[:, b] - np.median(t[:, b])) < .02).sum() > 2 else t[:, b] < .02
        o = np.argsort(t[edge, a])
        q, s = p[edge][o], t[edge, a][o]
        _, first = np.unique(np.round(s, 3), return_index=True)
        q, s = q[first], s[first]
        out.append(round(float(np.linalg.norm(np.diff(q, axis=0), axis=1).sum() / max(s[-1] - s[0], 1e-6)), 3))
    return out


def lone(bpy, g, material):
    """A mesh of these faces alone, with both sets of texture coordinates."""
    key, points, faces = {}, [], []
    for f in g["faces"]:
        for v in f.verts:
            if v.index not in key:
                key[v.index] = len(points)
                points.append(tuple(v.co))
        faces.append([key[v.index] for v in f.verts])
    me = bpy.data.meshes.new("Screen")
    me.from_pydata(points, [], faces)
    me.materials.append(material)
    for name, value in (("UVMap", g["q"]), ("Glass", g["t"])):
        me.uv_layers.new(name=name).data.foreach_set("uv", np.asarray(value, float).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(faces))
    me.normals_split_custom_set([tuple(n) for n in g["n"]])
    return me


def keep(bpy, bm, ob, normal, uv):
    """Writes the rest back, with the normals it had."""
    left = [normal[lo.index] for f in bm.faces for lo in f.loops]
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.normals_split_custom_set([tuple(n) for n in left])
    used = {p.material_index for p in ob.data.polygons}
    for k in reversed(range(len(ob.data.materials))):
        if k not in used:
            ob.data.materials.pop(index=k)


# ================================================================ a finished file
def places(nodes):
    """Seats, standing places and beds: (name, eye, the way they face), Y up as in the file."""
    out = []
    for name, m in nodes:
        for start, high in EYE.items():
            if re.fullmatch(start + r"\d+", name):
                face = m[:3, :3] @ np.array((0, 0, 1.0))      # a marker looks along Blender's -Y, which is +Z in the file
                face /= np.linalg.norm(face)
                out.append((name, m[:3, 3] + np.array((0, high, 0)) + face * (AHEAD if start == "Seat_" else 0), face))
        if re.fullmatch(r"Bed_\d+", name):       # somebody who sits up in bed, back to the pillow
            face = m[:3, :3] @ np.array((0, 0, 1.0))
            face /= np.linalg.norm(face)
            out.append((name, m[:3, 3] + np.array((0, .62, 0)) - face * .70, face))
    return out


def read(path):
    """Panes and places of a .glb."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from check_set import values
    from zfight import matrix
    with open(path, "rb") as f:
        f.read(12)
        j = json.loads(f.read(struct.unpack("<II", f.read(8))[0]))
        data = f.read(struct.unpack("<II", f.read(8))[0])
    world = {}

    def walk(i, m):
        world[i] = m @ matrix(j["nodes"][i])
        for c in j["nodes"][i].get("children", []):
            walk(c, world[i])
    for i in j["scenes"][0]["nodes"]:
        walk(i, np.eye(4))
    panes = []
    for i, n in enumerate(j["nodes"]):
        if n.get("name", "").startswith("Screen_") and "mesh" in n:
            (p, *more) = j["meshes"][n["mesh"]]["primitives"]
            get = lambda k: np.asarray(values(j, data, p["attributes"][k]), float) if k in p["attributes"] else None     # noqa: E731
            pos = get("POSITION") @ world[i][:3, :3].T + world[i][:3, 3]
            panes.append((n["name"], n.get("extras", {}), pos, get("TEXCOORD_1"), j["materials"][p["material"]]["name"] + ("" if not more else " AND MORE")))
    return panes, places([(n.get("name", ""), world[i]) for i, n in enumerate(j["nodes"]) if i in world])


def check(path):
    panes, seats = read(path)
    known = instruments()
    bad = 0
    print(f"{'pane':28s}{'shows':24s}{'size m':>14s}  {'from':9s}{'away':>7s}{'slant':>7s}{'aside':>7s}{'letters':>9s}")
    for name, extra, pos, uv, mat in panes:
        wrong = []
        if uv is None:
            print(name, "has no TEXCOORD_1")
            bad += 1
            continue
        if np.abs(uv.min(0)).max() > .001 or np.abs(uv.max(0) - 1).max() > .001:
            wrong.append("TEXCOORD_1 is not 0 to 1")
        right, down, mid = np.linalg.lstsq(np.c_[uv - .5, np.ones(len(uv))], pos, rcond=None)[0]
        out = np.cross(down, right)
        out /= np.linalg.norm(out)
        look = []
        for place, eye, face in seats:
            d = eye - mid
            away = np.linalg.norm(d)
            slant = math.degrees(math.acos(np.clip(d @ out / away, -1, 1)))
            flat = np.array((-d[0], 0, -d[2]))
            aside = math.degrees(math.acos(np.clip(flat @ face / max(np.linalg.norm(flat), 1e-6), -1, 1)))
            look.append((away if slant < 80 and aside < 80 else 99 + away, place, away, slant, aside, right @ np.cross(-d, (0, 1, 0)) > 0))
        _, place, away, slant, aside, straight = min(look)
        letters = math.degrees(extra["height_m"] * LETTER / known.get(extra.get("shows"), {"size": (0, 800)})["size"][1] * math.cos(math.radians(slant)) / away) * 60
        if extra.get("shows") not in known:
            wrong.append("its id is not in instruments.json")
        if not straight:
            wrong.append("mirrored")
        own = not name.startswith(("Screen_Wall", "Screen_Door"))
        if own and letters < LEAST and not extra.get("shows", "").startswith("keys"):
            wrong.append("too small to read")
        if own and slant > 65:
            wrong.append("too slanted")
        if extra.get("format") != known.get(extra.get("shows"), {}).get("format", "2D"):
            wrong.append("its format is not the one in instruments.json")
        bad += bool(wrong)
        print(f"{name:28s}{extra.get('shows', '-'):20s}{extra.get('format', '-'):4s}{extra['width_m']:7.3f}{extra['height_m']:7.3f}  {place:9s}{away:6.2f}m{slant:6.0f}°{aside:6.0f}°{letters:8.0f}'  {'; '.join(wrong)}")
    print(f"{len(panes)} panes, {bad} to look at. Letters: the smallest lettering in minutes of arc; {LEAST} is the least, 20 is comfortable")
    return bad


def free(bpy, Vector):
    """Does anything stand between a pane and whoever reads it?"""
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    dg, bad = bpy.context.evaluated_depsgraph_get(), 0
    eyes = [(o.name, o.matrix_world.translation + Vector((0, 0, EYE[k])) + o.matrix_world.to_3x3() @ Vector((0, -AHEAD if k == "Seat_" else 0, 0)))
            for o in bpy.data.objects for k in EYE if re.fullmatch(k + r"\d+", o.name)]
    for o in sorted((o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("Screen_")), key=lambda o: o.name):
        m, points, uv = o.matrix_world, [], o.data.uv_layers[-1].data
        disc = min((q.uv - Vector((0, 0))).length for q in uv) > .1
        for p in o.data.polygons:
            c, uc = p.center, sum((uv[i].uv for i in p.loop_indices), Vector((0, 0))) / len(p.loop_indices)
            for v, i in zip(p.vertices, p.loop_indices):
                for k in (.1, .4, .7, .97):
                    if all(RIM < q < 1 - RIM for q in uc.lerp(uv[i].uv, k)) and ((uc.lerp(uv[i].uv, k) - Vector((.5, .5))).length < .5 - RIM or not disc):
                        points.append(m @ c.lerp(o.data.vertices[v].co, k))
        n = sum((m.to_3x3() @ p.normal * p.area for p in o.data.polygons), Vector()).normalized()
        mid = sum(points, Vector()) / len(points)
        place, eye = min(((a, e) for a, e in eyes if (e - mid).normalized().dot(n) > .2), key=lambda q: (q[1] - mid).length, default=("", mid + n))
        if (eye - mid).length > 1.5:             # on a wall: from a step away
            place, eye = "in front", mid + n * .8
        ways = [(place, eye, None)] + ([(f"{OVER} m above", None, Vector((0, 0, 1)))] if n.z > .95 and o.get("format") == "3D" else [])
        for place, eye, d in ways:
            hit = {}
            for q in points:
                to = d or (eye - q).normalized()
                ok, _, _, _, what, _ = sc.ray_cast(dg, q + to * .0008, to, distance=OVER if d else (eye - q).length - .01)
                if ok:
                    hit[what.name] = hit.get(what.name, 0) + 1
            bad += bool(hit)
            print("FREE" if not hit else "COVERED", o.name, place, ", ".join(f"{100 * v / len(points):.0f}% by {k}" for k, v in hit.items()), flush=True)
    print("nothing stands in front of any pane" if not bad else f"{bad} panes are partly covered")


# ================================================================ what somebody sees from a seat
def view(path, words):
    import bpy
    from mathutils import Matrix, Vector
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import room_lamps
    opt = dict(w.split("=", 1) for w in words if "=" in w)
    only = [w for w in words if "=" not in w and w != "small"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(path))
    for o in bpy.data.objects:
        if o.name.startswith(("Collision", "Trigger", "Icosphere")):
            o.hide_render = True
            o.hide_viewport = True
    if "to" not in opt:
        return free(bpy, Vector)
    for m in bpy.data.materials:
        if m.name.startswith("Window glass"):
            nt = m.node_tree
            clear = nt.nodes.new("ShaderNodeBsdfTransparent")
            clear.inputs[0].default_value = (.95, .97, .98, 1)
            nt.links.new(clear.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
            m.surface_render_method = "BLENDED"
    room_lamps.as_area([o for o in bpy.data.objects if o.type == "LIGHT"])
    room_lamps.glow_for_the_eye()
    world = sc.world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    nt = world.node_tree
    c, v, r = [nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeTexVoronoi", "ShaderNodeValToRGB")]
    v.inputs["Scale"].default_value = 160
    r.color_ramp.elements[0].position, r.color_ramp.elements[0].color = .02, (1.4, 1.4, 1.5, 1)
    r.color_ramp.elements[1].position, r.color_ramp.elements[1].color = .06, (.001, .002, .006, 1)
    nt.links.new(c.outputs["Generated"], v.inputs["Vector"])
    nt.links.new(v.outputs["Distance"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    cam = sc.camera = bpy.data.objects.new("Eye", bpy.data.cameras.new("Eye"))
    sc.collection.objects.link(cam)
    cam.data.angle, cam.data.clip_start, cam.data.clip_end = math.radians(85), .03, 5000
    sc.render.engine, sc.eevee.taa_render_samples = "BLENDER_EEVEE_NEXT", 32
    sc.render.resolution_x, sc.render.resolution_y = (640, 360) if "small" in words else (1920, 1080)
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Medium High Contrast"
    up = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))           # Blender's axes to the file's, for places()
    bpy.context.view_layer.update()
    marks = [(o.name, np.array(up.to_4x4() @ o.matrix_world @ up.to_4x4().inverted())) for o in bpy.data.objects if o.type == "EMPTY"]
    for name, eye, face in places(marks):
        if only and name not in only:
            continue
        cam.location = up.inverted() @ Vector(eye)
        to = Matrix.Rotation(math.radians(-float(opt.get("turn", 0))), 3, "Z") @ (up.inverted() @ Vector(face))
        to.z = -math.tan(math.radians(float(opt.get("down", 24))))
        cam.rotation_euler = to.to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(os.path.abspath(opt["to"]), name + opt.get("as", "") + ".png")
        bpy.ops.render.render(write_still=True)
        print("SEEN", sc.render.filepath, flush=True)


if __name__ == "__main__":
    if "--" in sys.argv:
        words = sys.argv[sys.argv.index("--") + 1:]
        view(words[0], words[1:])
    elif len(sys.argv) > 1:
        sys.exit(1 if sum(check(p) for p in sys.argv[1:]) else 0)
    else:
        sys.exit(__doc__)
