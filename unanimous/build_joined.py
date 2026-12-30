"""The Joined: people of any species in one seamless garment, and the thin sealed form they wear in vacuum.

    run_blender.py build_joined.py human | marowen | selvane | eva
    then run_blender.py ../tools/movement.py <file> <file> joined_settings.json   on the crew files
    then python seam_follow.py <files>   so the lit seam moves exactly with the cloth

Rig and hands come from the Common Resolve officer, the faces from tools/face_species.py. The garment is measured from the
officer, rebuilt as closed forms, fused into one surface without a join, and skinned from the officer's own weights.
One pale lit seam runs from the left temple past the jaw and on down the garment.
"""
import json
import struct
import sys
import os
import bmesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.join(FLEET, "tools"))
import head_model as H
from face_species import dressed, TONES

HUMAN = os.path.join(FLEET, "common-resolve")
PEOPLE = dict(human="brown", marowen="amber", selvane="teal")
SEAM = dict(kind="band", mat="joined", path=[(66, 19), (68, 8), (66, -8), (59, -26), (51, -44), (47, -60)], size=.0024, flat=.6, mirror=False, **{"raise": .35})
CALM = dict(mouth=dict(smile=1.2), brows=dict(arch=1.6, tilt=1.5))


def mats():
    global CLOTH, INK, LIT, PALE, CLEAR, SUN
    CLOTH = add_mat(material("Joined cloth", (.66, .63, .625), 0, .46))
    INK = add_mat(material("Joined black", (.016, .015, .018), .1, .28))
    LIT = add_mat(material("Joined seam", (1, .70, .74), 0, .4, 2.2, (1, .56, .62)))
    PALE = add_mat(material("Joined porcelain", (.70, .675, .67), .05, .2))
    CLEAR = add_mat(material("Clear face", (.90, .86, .87), 0, .04, alpha=.13))
    SUN = add_mat(material("Sun face", (.014, .012, .015), 0, .22))


def bring(path):
    bpy.ops.import_scene.gltf(filepath=os.path.join(HUMAN, path), bone_heuristic="BLENDER")
    for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]:
        bpy.data.objects.remove(o)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    rig.animation_data.action = None
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    return rig


# ---------------------------------------------------------------- measuring the officer
def pick(body, name, want):
    """A copy of the officer keeping only the faces that `want` accepts (material name, middle)."""
    o = body.copy()
    o.data = body.data.copy()
    o.name = name
    bpy.context.collection.objects.link(o)
    names = [m.name.split(".")[0] for m in o.data.materials]
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not want(names[f.material_index], f.calc_center_median())], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    return o


def main_bone(o):
    g = {x.index: x.name for x in o.vertex_groups}
    return np.array([g[max(v.groups, key=lambda q: q.weight).group] if v.groups else "" for v in o.data.vertices])


def limb(g, co, bones, ts, first, last, grow=0.0):
    """A closed tube through bone points, as thick as the officer is there."""
    path = [V(p) for p in bones]
    lens = np.cumsum([0] + [(b - a).length for a, b in zip(path, path[1:])])
    rows = []
    for t in ts:
        s = first + (last - first) * t
        i = int(np.clip(np.searchsorted(lens, s, side="right") - 1, 0, len(path) - 2))
        a, b = path[i], path[i + 1]
        d = (b - a).normalized()
        c = a + d * (s - lens[i])
        u = V((0, 1, 0))
        w = d.cross(u).normalized()
        rel = co - np.array(c)
        near = rel[(np.abs(rel @ np.array(d)) < .022) & (np.linalg.norm(rel, axis=1) < .14)]
        ru, rw = [np.percentile(np.abs(near @ np.array(q)), 97) if len(near) > 8 else None for q in (u, w)]
        rows.append([c, u, w, ru, rw])
    known = [r for r in rows if r[3] is not None]
    for i, r in enumerate(rows):                                                   # too few points to measure: as its nearest neighbor
        if r[3] is None:
            r[3:] = min(known, key=lambda q: (q[0] - r[0]).length)[3:]
    for _ in range(2):
        for j in (3, 4):
            v = [r[j] for r in rows]
            for i in range(1, len(rows) - 1):
                rows[i][j] = (v[i - 1] + 2 * v[i] + v[i + 1]) / 4
    a = np.linspace(0, 2 * np.pi, 20, endpoint=False)
    g.rings([[tuple(c + u * float((ru + grow) * math.cos(q)) + w * float((rw + grow) * math.sin(q))) for q in a] for c, u, w, ru, rw in rows], PORCELAIN)


def torso(g, co, bone, low, flare, grow=0.0, neck=1.0, seat=False):
    """Hips to collar as one closed form."""
    mid = np.isin(bone, ("hips", "spine", "chest", "neck", "shoulder_L", "shoulder_R", "thigh_L", "thigh_R"))
    rows = []
    for z in np.linspace(max(low, .76), 1.40, 24):
        r = co[mid & (np.abs(co[:, 2] - z) < .016)]
        x = min(np.percentile(np.abs(r[:, 0]), 96), .185)
        rows.append([z, x, np.percentile(r[:, 1], 3), np.percentile(r[:, 1], 97)])
    v = np.array(rows)
    for _ in range(4):
        v[1:-1, 1:] = (v[:-2, 1:] + 2 * v[1:-1, 1:] + v[2:, 1:]) / 4
    for z in np.linspace(.74, low, 5) if low < .74 else ():                       # a longer hem than the officer's
        k = (.76 - z) * flare
        v = np.vstack([[z, v[0, 1] + .012 * k * 10 / 3, v[0, 2] - .004, v[0, 3] + .004], v])
    v = np.vstack([v, [1.418, .125, -.076, .092], [1.436, .092, -.070, .088], *([z, .077 * neck + e, .010 - .078 * neck, .010 + .078 * neck] for z, e in ((1.455, .001), (1.48, 0), (1.54, 0)))])
    for sx in (1, -1):                                                             # the slope from neck to shoulder
        g.wire([(0, .006, 1.392), (sx * .07, .006, 1.390), (sx * .125, .005, 1.382), (sx * .160, .005, 1.368), (sx * .188, .005, 1.342), (sx * .215, .005, 1.312)], [.058 + grow, .058 + grow, .060 + grow, .055 + grow, .046, .034], PORCELAIN, 18)
    if seat:                                                                       # rounded under, so the legs grow out of it
        x, y0, y1 = v[0, 1:]
        v = np.vstack([[[v[0, 0] - dz, x * k, y0 * k, y1 * k] for dz, k in ((.075, .35), (.062, .62), (.035, .86))], v])
    a = np.linspace(0, 2 * np.pi, 44, endpoint=False)
    e = lambda q: np.sign(q) * np.abs(q) ** (2 / 2.3)
    g.rings([[(float((x + grow) * e(math.cos(q))), float((y0 + y1) / 2 + ((y1 - y0) / 2 + grow) * e(math.sin(q))), float(z)) for q in a] for z, x, y0, y1 in v], PORCELAIN)


def fuse(g, name, size, target, rounds=5, soft=None):
    """One surface out of overlapping closed forms."""
    o = g.obj(name)
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new("Remesh", "REMESH")
    m.mode, m.voxel_size = "VOXEL", size
    s = o.modifiers.new("Smooth", "SMOOTH")
    s.factor, s.iterations = .5, rounds
    flat(o)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    seen, best = set(), []
    for f in bm.faces:                                                             # only the outer skin, nothing left inside
        if f in seen:
            continue
        part, todo = [], [f]
        seen.add(f)
        while todo:
            q = todo.pop()
            part.append(q)
            for e in q.edges:
                for n in e.link_faces:
                    if n not in seen:
                        seen.add(n)
                        todo.append(n)
        best.append(part)
    best.sort(key=len)
    bmesh.ops.delete(bm, geom=[f for p in best[:-1] if len(p) < len(best[-1]) * .4 for f in p], context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    mend(o)
    if soft:                                                                       # melt the joints between these heights further
        k = o.vertex_groups.new(name="soft")
        for v in o.data.vertices:
            w = float(min(smoothstep(soft[0], soft[0] + .05, v.co.z), 1 - smoothstep(soft[1] - .05, soft[1], v.co.z))) if abs(v.co.x) < .24 else 0
            if w > 0:
                k.add([v.index], w, "REPLACE")
        s = o.modifiers.new("Soft", "SMOOTH")
        s.factor, s.iterations, s.vertex_group = .5, 60, "soft"
        flat(o)
    n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    if n > target:
        d = o.modifiers.new("Fewer", "DECIMATE")
        d.ratio, d.use_symmetry = target / n, True
        flat(o)
    unfold(o)
    return o


def mend(o):
    """Fills small pits: a point lying well below the gentle surface round it is lifted onto that surface."""
    me = o.data
    P = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", P)
    P = P.reshape(-1, 3)
    E = np.empty(len(me.edges) * 2, int)
    me.edges.foreach_get("vertices", E)
    a, b = np.concatenate([E.reshape(-1, 2), E.reshape(-1, 2)[:, ::-1]]).T
    n = np.maximum(np.bincount(a, minlength=len(P)), 1)[:, None]
    mean = lambda Q: np.stack([np.bincount(a, Q[b, i], len(P)) for i in range(3)], 1) / n
    lifted = 0
    for _ in range(4):
        N = np.empty(P.size)
        me.vertex_normals.foreach_get("vector", N)
        N, S = N.reshape(-1, 3), P
        for _ in range(12):
            S = mean(S)
        for _ in range(3):
            N = mean(N)
        up = np.einsum("ij,ij->i", S - P, N)
        w = np.clip((up - .0008) / .0008, 0, 1)
        lifted = max(lifted, int((w > .5).sum()))
        P = P + (S - P) * w[:, None]
        me.vertices.foreach_set("co", P.ravel())
        me.update()
    print("CHECK pits filled", o.name, lifted, "points")


def unfold(o):
    """Irons out slivers and tiny folds the simplifying left behind: faces that look a very different way than all around them."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0012)
    bmesh.ops.dissolve_degenerate(bm, dist=.0008, edges=bm.edges)
    first = None
    for _ in range(25):
        bm.normal_update()
        bad = set()
        for v in bm.verts:
            ring = {f for w in (e.other_vert(v) for e in v.link_edges) for f in w.link_faces}
            m = sum((f.normal * f.calc_area() for f in ring), V((0, 0, 0)))
            if m.length and any(f.normal.dot(m.normalized()) < .45 for f in v.link_faces):
                bad.add(v)
        first = len(bad) if first is None else first
        if not bad:
            break
        for v in bad:
            q = [e.other_vert(v).co for e in v.link_edges]
            v.co = v.co.lerp(sum(q, V((0, 0, 0))) / len(q), .7)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(o.data)
    bm.free()
    print("CHECK folds ironed", o.name, first, "->", len(bad))


def flat(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear()
    o.data = me


def open_edge(o, co, no, folds, back_way=None):
    """Cuts at a plane, drops what lies beyond it, and turns the edge inward. folds: (toward the middle, along the plane's back)."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    cut = bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=co, plane_no=no, clear_outer=True)
    edges = [e for e in bm.edges if e.is_boundary and all(abs((v.co - V(co)).dot(V(no).normalized())) < 1e-4 for v in e.verts)]
    n = V(no).normalized()
    for inward, back in folds:
        r = bmesh.ops.extrude_edge_only(bm, edges=edges)["geom"]
        vs = [x for x in r if isinstance(x, bmesh.types.BMVert)]
        edges = [x for x in r if isinstance(x, bmesh.types.BMEdge) and all(v in set(vs) for v in x.verts)]
        c = sum((v.co for v in vs), V((0, 0, 0))) / len(vs)
        for v in vs:
            v.co += V((c.x - v.co.x, c.y - v.co.y, 0)).normalized() * inward - (V(back_way) if back_way else n) * back
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()


# ---------------------------------------------------------------- skinning
def skin(o, source, rig):
    """Takes the weights of the nearest point on `source`."""
    o.vertex_groups.clear()
    bvh = BVHTree.FromPolygons([v.co[:] for v in source.data.vertices], [p.vertices[:] for p in source.data.polygons])
    names = {g.index: g.name for g in source.vertex_groups}
    groups = {}
    P = source.data.polygons
    W = []
    for v in o.data.vertices:
        hit = bvh.find_nearest(v.co)
        w = {}
        vs = P[hit[2]].vertices
        d = np.array([1 / ((source.data.vertices[i].co - hit[0]).length + 1e-5) for i in vs])
        for i, k in zip(vs, d / d.sum()):
            for g in source.data.vertices[i].groups:
                w[names[g.group]] = w.get(names[g.group], 0) + g.weight * k
        W.append(w)
    near = [[] for _ in W]
    for e in o.data.edges:
        a, b = e.vertices
        near[a].append(b)
        near[b].append(a)
    for _ in range(4):                                                             # soft folds rather than creases
        W = [{k: (w.get(k, 0) + sum(W[j].get(k, 0) for j in n) / max(1, len(n))) / 2 for k in set(w).union(*(W[j] for j in n))} for w, n in zip(W, near)]
    for i, w in enumerate(W):
        top = sorted(w.items(), key=lambda q: -q[1])[:4]
        s = sum(q for _, q in top)
        for k, q in top:
            if q / s > .004:
                groups.setdefault(k, o.vertex_groups.get(k) or o.vertex_groups.new(name=k)).add([i], q / s, "REPLACE")
    hold(o, rig)


def hold(o, rig, bone=None):
    if bone:
        o.vertex_groups.new(name=bone).add(range(len(o.data.vertices)), 1, "REPLACE")
    o.parent = rig
    m = o.modifiers.new("Armature", "ARMATURE")
    m.object = rig


def paint(o, choose):
    """Materials by face middle, and smooth shading."""
    used = []
    o.data.materials.clear()
    for p in o.data.polygons:
        k = choose(p.center)
        if k not in used:
            used.append(k)
            o.data.materials.append(MATS[k])
        p.material_index = used.index(k)
        p.use_smooth = True
    box_uv(o.data)


def ribbon(g, tree, pts, wide, lift, mat, axis_y=.008):
    """A flat strip lying on the garment along (angle from straight ahead toward the left, height) points."""
    s = np.linspace(0, len(pts) - 1, 70)
    P = np.array(pts, float)
    for _ in range(1):
        a, z = [np.interp(s, range(len(P)), P[:, i]) for i in (0, 1)]
    k = np.hanning(15) / np.hanning(15).sum()
    a, z = [np.convolve(np.pad(q, 7, mode="reflect", reflect_type="odd"), k, "valid") for q in (a, z)]
    mid, nrm = [], []
    for q, h in zip(a, z):
        d = V((math.sin(math.radians(q)), -math.cos(math.radians(q)), 0))
        hit = tree.ray_cast(V((0, axis_y, h)) + d * .6, -d)
        mid.append(hit[0])
        nrm.append(hit[1])
    mid, nrm = np.array(mid), np.array(nrm)
    for _ in range(3):
        nrm[1:-1] = nrm[:-2] + nrm[1:-1] + nrm[2:]
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    along = np.gradient(mid, axis=0)
    side = np.cross(along, nrm)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    rows = []
    for x in (-1, -.8, 0, .8, 1):
        row = []
        for m, n, c in zip(mid, nrm, side):
            p = V(m + c * x * wide / 2)
            loc, no, _, _ = tree.find_nearest(p)
            row.append(np.array(loc) + np.array(no) * (lift if abs(x) < .9 else -.001))
        rows.append(row)
    g.sheet(np.array(rows).transpose(1, 0, 2), mat, (0, axis_y, 1.15), toward=False)


# ---------------------------------------------------------------- the head
def head(kind, rig, top, unit, chin, tone=None, sink=.055):
    spec = dressed(kind, tone or PEOPLE[kind])
    h = dict(spec["head"])
    for k, v in CALM.items():
        if h.get(k, {}) is not None:
            h[k] = h.get(k, {}) | {a: b if k != "mouth" else (h.get(k, {}).get("smile", 1.6) + b) / 2 for a, b in v.items()}
    h["signs"] = [*h.get("signs", ()), SEAM]
    spec["head"] = h
    spec["colors"] = dict(sign_joined=((.95, .70, .73), .4, 0))
    half = h.get("height", .112)
    neck = rig.data.bones["neck"].head_local.z
    o = H.build(kind, spec, floor=-(chin + half * unit - neck + sink) / unit)
    hi = max(v.co.z for v in o.data.vertices)
    H.attach(o, rig, chin + unit * (hi + half), chin, y=.004)
    o.name = f"joined_{kind}_Head"
    mat = o.data.materials[0]                                                      # the seam is lit: a picture that is black but for one cell
    uv = np.empty(len(o.data.uv_layers[0].data) * 2, np.float32)
    o.data.uv_layers[0].data.foreach_get("uv", uv)
    keys = list(H.colors(spec))
    i = keys.index("sign_joined")
    px = np.zeros((32, 32, 4), np.float32)
    px[..., 3] = 1
    px[i // 8 * 4:i // 8 * 4 + 4, i % 8 * 4:i % 8 * 4 + 4, :3] = (1, .78, .81)
    im = bpy.data.images.new(kind + "_face_light", 32, 32)
    im.pixels.foreach_set(px.ravel())
    im.pack()
    nt = mat.node_tree
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image, t.interpolation = im, "Closest"
    b = nt.nodes["Principled BSDF"]
    nt.links.new(t.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 1.6
    return o, spec


UNIT, CHIN = 1.04, 1.503                                                           # head scale and chin height that suit this body


def write_tones(kind, stem):
    folder, info = os.path.join(HERE, stem + "_tones"), {}
    os.makedirs(folder, exist_ok=True)
    for t in TONES[kind]:
        s = dressed(kind, t)
        s["colors"] = dict(sign_joined=((.95, .70, .73), .4, 0))
        m, _ = H.palette("t", H.colors(s), False)
        im = next(n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image.colorspace_settings.name == "sRGB")
        im.filepath_raw, im.file_format = os.path.join(folder, t + ".png"), "PNG"
        im.save()
        info[t] = dict(face_picture=f"{stem}_tones/{t}.png", skin_linear=[round(c, 4) for c in s["skin"]], hair_linear=[round(c, 4) for c in s["hair"]])
    json.dump(info, open(os.path.join(HERE, stem + ".tones.json"), "w"), indent=1)


def save(rig, stem):
    rig.data.pose_position = "POSE"
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    for t in rig.animation_data.nla_tracks:
        t.mute = False
    bpy.context.scene.frame_set(1)
    bpy.ops.object.select_all(action="DESELECT")
    for o in [rig, *rig.children_recursive]:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, stem + ".glb"), export_format="GLB", use_selection=True, export_animation_mode="NLA_TRACKS", export_morph=True,
                              export_apply=False, export_skins=True, export_extras=True, export_optimize_animation_size=False)
    ms = [o for o in rig.children_recursive if o.type == "MESH" and not o.name.startswith("Collision")]
    print("BUILD", stem, "triangles", sum(len(p.vertices) - 2 for o in ms for p in o.data.polygons), {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in ms},
          "materials", len({m.name for o in ms for m in o.data.materials}))


ARM = lambda rig, s: [rig.data.bones[f"{b}_{s}"].head_local for b in ("upper_arm", "forearm", "hand")]
LEG = lambda rig, s: [rig.data.bones[f"{b}_{s}"].head_local for b in ("thigh", "shin", "foot")]
LINE = [(47, 1.463), (44, 1.425), (34, 1.36), (22, 1.22), (12, 1.06), (6, .90), (3, .78), (2, .692)]


def boots(g_or_none, src):
    """The officer's boots with their holes closed, ready to be fused."""
    bm = bmesh.new()
    bm.from_mesh(src.data)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    v = np.array([v.co[:] for v in bm.verts])
    f = [tuple(q.index for q in p.verts) for p in bm.faces]
    bm.verts.index_update()
    f = [tuple(q.index for q in p.verts) for p in bm.faces]
    g_or_none.add(v, f, PORCELAIN, orient=False)
    bm.free()


def crew(kind):
    fresh()
    mats()
    rig = bring("crew/officer_slate.glb")
    for t in list(rig.animation_data.nla_tracks):
        if t.name != "Greeting":
            rig.animation_data.nla_tracks.remove(t)
    unit, chin = UNIT, CHIN
    body = bpy.data.objects["BridgeOfficer"]
    coat = pick(body, "src_coat", lambda m, c: m == "Coat slate")
    leg = pick(body, "src_leg", lambda m, c: m == "Trousers" or (m == "Boots" and c.z < .6))
    boot = pick(body, "src_boot", lambda m, c: m == "Boots" and c.z < .6)
    hands = pick(body, "Hands", lambda m, c: m == "Skin")
    cc, cb = np.array([v.co for v in coat.data.vertices]), main_bone(coat)
    lc = np.array([v.co for v in leg.data.vertices])
    g = Geo()
    torso(g, cc, cb, .62, .5, neck=.86 if kind == "selvane" else 1)
    for s in "LR":
        L = ARM(rig, s)
        n = sum((b - a).length for a, b in zip(L, L[1:]))
        limb(g, cc[[b.endswith("_" + s) and "shoulder" not in b for b in cb]], L, np.linspace(0, 1, 18), -.018, n - .004)
    top = fuse(g, "Garment", .0065, 8600, 12)
    open_edge(top, (0, 0, 1.483), (0, -.30, 1), [(.004, -.001), (.004, .003), (.0015, .035)], (0, 0, 1))
    open_edge(top, (0, 0, .660), (0, 0, -1), [(.003, -.001), (.006, .004), (.030, .045)])
    paint(top, lambda c: CLOTH)
    skin(top, coat, rig)
    g = Geo()
    boots(g, boot)
    for s in "LR":
        L = LEG(rig, s)
        limb(g, lc[lc[:, 0] * (1 if s == "L" else -1) > 0], L, np.linspace(0, 1, 16), .02, .62)
    low = fuse(g, "Legs", .0065, 4400, 6)
    for v in low.data.vertices:                                                    # slimmer where the coat hides them, so they stay under it seated
        k = float(smoothstep(.70, .82, v.co.z)) * .20
        hip = LEG(rig, "L" if v.co.x > 0 else "R")[0]
        v.co.x += (hip.x - v.co.x) * k
        v.co.y += (hip.y - v.co.y) * k
    paint(low, lambda c: INK)
    skin(low, leg, rig)
    # the seam goes on down the garment in black, with its light in the middle; a black line down the back
    tree = BVHTree.FromObject(top, bpy.context.evaluated_depsgraph_get())
    g = Geo()
    ribbon(g, tree, LINE, .0125, .0014, INK)
    ribbon(g, tree, LINE, .0036, .0024, LIT)
    ribbon(g, tree, [(180, 1.482), (180, 1.40), (180, 1.2), (180, 1.0), (180, .8), (180, .692)], .009, .0008, INK)
    line = g.obj("Seam", angle=60)
    skin(line, top, rig)
    hands.data.materials.clear()
    hands.data.materials.append(material("Skin", (.4, .2, .1), 0, .6))
    for p in hands.data.polygons:
        p.material_index = 0
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o not in (top, low, line, hands) or o.type == "EMPTY":
            bpy.data.objects.remove(o)
    o, spec = head(kind, rig, None, unit, chin)
    hands.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*spec["skin"], 1)
    stem = f"joined_{kind}_crew"
    check_collar(o, top)
    save(rig, stem)
    write_tones(kind, stem)


def check_collar(face, top):
    t = BVHTree.FromObject(top, bpy.context.evaluated_depsgraph_get())
    co = np.array([v.co for v in face.data.vertices])
    n = co[(co[:, 2] > 1.43) & (co[:, 2] < 1.49)]
    d = [t.find_nearest(V(p))[3] for p in n]
    print(f"CHECK collar to neck: nearest {min(d) * 1000:.1f} mm; lowest face point {co[:, 2].min():.3f}")


# ---------------------------------------------------------------- the sealed form
HC, HR, RIM = V((0, 0, 1.615)), (.133, .161, .161), 1.482


def shell(grow, lo, hi, tilt, mat, n=40, m=18):
    """Part of the helmet between two angles from its face axis."""
    ax = V((0, -math.cos(math.radians(tilt)), math.sin(math.radians(tilt))))
    u = V((1, 0, 0))
    w = ax.cross(u)
    g = Geo()
    P = [[tuple(HC[i] + (ax * math.cos(a) + (u * math.cos(b) + w * math.sin(b)) * math.sin(a))[i] * (HR[i] + grow) for i in range(3)) for b in np.linspace(0, 2 * np.pi, n, endpoint=False)]
         for a in np.linspace(math.radians(lo), math.radians(hi), m)]
    P = np.array(P)
    g.grid(P, mat, wrap_v=True, orient=False)
    return g, P


def eva():
    fresh()
    mats()
    rig = bring("crew/officer_slate.glb")
    unit, chin = UNIT, CHIN
    body = bpy.data.objects["BridgeOfficer"]
    src = pick(body, "src_all", lambda m, c: m != "Skin" and not (m == "Coat slate" and c.z < .86) and not (m == "Boots" and c.z > .6))
    boot = pick(body, "src_boot", lambda m, c: m == "Boots" and c.z < .6)
    hands = pick(body, "Gloves", lambda m, c: m == "Skin")
    gone = [o for o in bpy.data.objects if o not in (src, boot, hands)]
    for o in (src, boot, hands):
        o.parent = None
        o.modifiers.clear()
    bones = {k: [V(p) for p in f(rig, s)] for s in "LR" for k, f in ((("arm", s), ARM), (("leg", s), LEG))}
    for o in gone:
        bpy.data.objects.remove(o)
    rig = bring("human_eva.glb")                                                   # same skeleton, with the spacewalk clips and the thruster places
    for o in list(rig.children_recursive):
        if o.type == "MESH" and not o.name.startswith("Collision") or o.name.startswith("human_Head"):
            bpy.data.objects.remove(o)
    bpy.context.view_layer.objects.active = rig                                    # the dark face turns about the middle of this helmet
    bpy.ops.object.mode_set(mode="EDIT")
    vb = rig.data.edit_bones["visor"]
    vb.translate(HC - vb.head)
    bpy.ops.object.mode_set(mode="OBJECT")
    co, bone = np.array([v.co for v in src.data.vertices]), main_bone(src)
    g = Geo()
    torso(g, co, bone, .885, 0, .004, seat=True)
    boots(g, boot)
    for s in "LR":
        L = bones["arm", s]
        n = sum((b - a).length for a, b in zip(L, L[1:]))
        limb(g, co[[b.endswith("_" + s) and ("arm" in b or "hand" in b) for b in bone]], L, np.linspace(0, 1, 18), -.018, n + .004, .003)
        limb(g, co[(co[:, 0] * (1 if s == "L" else -1) > 0) & (co[:, 2] < .96)], bones["leg", s], np.linspace(0, 1, 18), -.02, .62, .003)
    suit = fuse(g, "Sealed_Form", .0065, 11000, 12, (.76, 1.04))
    open_edge(suit, (0, 0, 1.466), (0, 0, 1), [(.004, .002), (.002, .03)])
    paint(suit, lambda c: CLOTH)
    skin(suit, src, rig)
    tree = BVHTree.FromObject(suit, bpy.context.evaluated_depsgraph_get())
    g = Geo()
    line = [(a, z) for a, z in LINE if z > .9] + [(1, .93)]
    line[0] = (47, 1.458)
    ribbon(g, tree, line, .0125, .0008, INK)
    ribbon(g, tree, line, .0036, .0016, LIT)
    seam = g.obj("Seam", angle=60)
    skin(seam, suit, rig)
    g = Geo()                                                                      # seals at wrist, knee-high boot and ankle: thin black rings
    for s in "LR":
        L = bones["arm", s]
        d = (L[2] - L[1]).normalized()
        for back in (.012, .030):
            c = L[2] - d * back
            g.torus(aim(c, d, (0, 1, 0)), .0372, .0052, INK, 28, 8, .94)
    cuffs = g.obj("Wrist_Seals", angle=60)
    skin(cuffs, src, rig)
    bm = bmesh.new()                                                               # gloves: the bare hand, a little fuller
    bm.from_mesh(hands.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * .0022
    bm.to_mesh(hands.data)
    bm.free()
    paint(hands, lambda c: PALE)
    hold(hands, rig)
    # the helmet: a clear face in a porcelain egg, open below for the neck
    g, _ = shell(0, 76, 180, 14, PALE)
    g2, _ = shell(-.004, 73, 180, 14, INK)
    back, inner = g.obj("Helmet", angle=60), g2.obj("Helmet_Lining", angle=60)
    inner.data.flip_normals()
    for o in (back, inner):
        open_edge(o, (0, 0, RIM), (0, 0, -1), [])
    clear = shell(-.0015, .02, 76.5, 14, CLEAR, 40, 14)[0].obj("ClearVisor", angle=60)
    g = Geo()
    _, P = shell(.0005, 76, 78, 14, PALE, 40, 2)
    g.wire([V(p) for p in P[0]], .0048, INK, 8, closed=True)
    a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    cut = lambda z, k=0: [V(((HR[0] + k) * math.sqrt(1 - ((z - HC.z) / HR[2]) ** 2) * math.cos(q), (HR[1] + k) * math.sqrt(1 - ((z - HC.z) / HR[2]) ** 2) * math.sin(q), z)) for q in a]
    g.wire(cut(RIM + .001, -.002), .0055, INK, 8, closed=True)
    for s in (1, -1):                                                              # lamps low on each side
        c = V((s * (HR[0] + .002), .018, HC.z + .028))
        g.lathe(aim(c, (s, -.35, 0), (0, 0, 1)), [(-.012, .019), (.006, .019), (.010, .015)], PALE, n=20)
        g.lathe(aim(c + V((0, 0, 0)), (s, -.35, 0), (0, 0, 1)), [(.0095, .0145), (.0125, .012)], LIT, n=20)
    rim = g.obj("Helmet_Rim", angle=50)
    g = Geo()                                                                      # soft neck between collar and helmet
    rows = []
    lo, hi = 1.440, RIM + .012
    for i, z in enumerate(np.linspace(lo, hi, 13)):                                # wide where it meets the collar lining, wider at the helmet
        t, k = (z - lo) / (hi - lo), (.003 if i % 2 else 0)
        rows.append([(float((.0665 + .004 * t + k) * math.cos(q)), float(.010 - .010 * t + (.0675 + .016 * t + k) * math.sin(q)), float(z)) for q in a])
    g.rings(rows, INK, caps=(False, False))
    gaiter = g.obj("Neck_Seal", angle=60)
    for o in (back, inner, rim):
        hold(o, rig, "head")
    hold(clear, rig, "head")
    hold(gaiter, rig)
    ga, gb = gaiter.vertex_groups.new(name="head"), gaiter.vertex_groups.new(name="neck")
    for v in gaiter.data.vertices:
        k = float(smoothstep(1.445, RIM, v.co.z))
        ga.add([v.index], k, "REPLACE")
        gb.add([v.index], 1 - k, "REPLACE")
    # the dark face for sunlight, modeled closed and stored where the clip begins
    dark = shell(.0052, .02, 82, 14, SUN, 40, 14)[0].obj("SunVisor", angle=60)
    pose_end = {}
    for t in rig.animation_data.nla_tracks:
        t.mute = t.name != "Visor_Close"
    rig.data.pose_position = "POSE"
    end = next(t for t in rig.animation_data.nla_tracks if t.name == "Visor_Close").strips[0].frame_end
    bpy.context.scene.frame_set(int(end))
    bpy.context.view_layer.update()
    pb = rig.pose.bones["visor"]
    closed = pb.matrix @ pb.bone.matrix_local.inverted()
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    at_start = pb.matrix @ pb.bone.matrix_local.inverted()
    dark.data.transform(closed.inverted())
    print("CHECK visor turns", round(math.degrees((at_start.inverted() @ closed).to_quaternion().angle), 1), "degrees")
    hold(dark, rig, "visor")
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    # the thruster pack: one thin loop worn on the back, the shape of the ship
    g = Geo()
    half = [(0, .222, 1.535), (.13, .198, 1.565), (.235, .105, 1.572), (.292, .085, 1.53), (.325, .150, 1.36), (.325, .235, 1.17), (.290, .285, 1.00), (.20, .305, .925), (0, .300, .905)]
    loop = [V(p) for p in half] + [V((-x, y, z)) for x, y, z in half[-2:0:-1]]
    P = np.array(loop)
    for _ in range(3):
        P = np.stack([(np.roll(P, 1, 0) + 6 * P + np.roll(P, -1, 0)) / 8, (P + np.roll(P, -1, 0)) / 2], 1).reshape(-1, 3)
    P = P[::2]
    g.wire([V(p) for p in P], .021, PALE, 10, closed=True)
    out = [V(p) + (V(p) - V((0, .20, 1.25))).normalized() * .0195 for p in P]
    g.wire(out, .0032, LIT, 6, closed=True)
    for z, y in ((1.40, .10), (1.10, .10)):                                        # two arms hold it to the spine
        hit = tree.ray_cast(V((0, .6, z)), V((0, -1, 0)))[0]
        far = min((V(p) for p in P if p[0] >= 0), key=lambda p: abs(p.z - (1.535 if z > 1.2 else .91)) + abs(p.x))
        g.wire([hit - V((0, .01, 0)), hit + V((0, .05, .01)), far], [.026, .017, .016], PALE, 10)
    fix = []
    for e in rig.children_recursive:
        if e.name.startswith("RCS_"):
            M = e.matrix_world
            d = -(M.to_3x3() @ V((0, 1, 0))).normalized()
            g.lathe(aim(e.matrix_world.translation, d), [(-.030, .012), (-.012, .0105), (0, .0135), (-.004, .010)], INK, caps=(True, True), n=14)
    pods = {}
    for e in rig.children_recursive:
        if e.name.startswith("RCS_"):
            p = e.matrix_world.translation
            pods.setdefault((round(p.x / abs(p.x)), p.z > 1.3), []).append(p.copy())
    for (sx, up), ps in pods.items():
        c = V((sx * .262, .06, 1.56)) if up else V((sx * .262, .275, .985))
        g.ball(T(*c), (.062, .062, .062), PALE, 20, 14)
    pack = g.obj("Thruster_Loop", angle=50)
    hold(pack, rig, "chest")
    g = Geo()
    q = tree.ray_cast(V((.30, .0, 1.0)), V((-1, 0, 0)))[0]
    g.torus(aim(q + V((.012, 0, -.012)), (0, 1, 0), (0, 0, 1)), .017, .0035, PALE, 22, 8)
    g.lathe(aim(q - V((.004, 0, 0)), (1, 0, 0), (0, 0, 1)), [(0, .013), (.006, .011)], INK, n=18)
    ring = g.obj("Tether_Ring", angle=50)
    hold(ring, rig, "hips")
    for e in rig.children_recursive:
        if e.name == "Tether":
            m = e.matrix_world.copy()
            m.translation = q + V((.012, 0, -.03))
            e.matrix_world = m
        if e.name.startswith("Lamp_"):
            sx = 1 if e.name.endswith("L") else -1
            e.matrix_world = facing_matrix(V((sx * (HR[0] + .014), .012, HC.z + .028)), (sx * .35, -1, 0))
    for o in (src, boot):
        bpy.data.objects.remove(o)
    face, spec = head("human", rig, None, unit, chin)
    worst = (9, "")
    for k in face.data.shape_keys.key_blocks:
        c = np.array([p.co[:] for p in k.data])
        c = c[c[:, 2] > RIM + .006]
        q = np.linalg.norm((c - np.array(HC)) / (np.array(HR) - .0045), axis=1)
        d = (1 - q) * np.linalg.norm(c - np.array(HC), axis=1) / np.maximum(q, 1e-6)
        worst = min(worst, (float(d.min()), k.name))
    print(f"CHECK helmet: the head stays {worst[0] * 1000:.1f} mm inside at the closest ({worst[1]})")
    save(rig, "joined_eva")
    split_clips(os.path.join(HERE, "joined_eva.glb"))
    write_tones("human", "joined_eva")


def facing_matrix(loc, forward):
    m = V(forward).normalized().to_track_quat("-Y", "Z").to_matrix().to_4x4()
    m.translation = loc
    return m


def split_clips(path):
    """Visor_Close holds only the dark face and the body clips leave it alone, so the game can play both at once."""
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    g, rest = json.loads(raw[20:20 + n]), raw[20 + n:]
    for a in g["animations"]:
        if a["name"] in ("Mouth_Talk", "Blink"):
            continue
        a["channels"] = [c for c in a["channels"] if (g["nodes"][c["target"]["node"]]["name"] == "visor") == (a["name"] == "Visor_Close")]
        used = sorted({c["sampler"] for c in a["channels"]})
        a["samplers"] = [a["samplers"][i] for i in used]
        for c in a["channels"]:
            c["sampler"] = used.index(c["sampler"])
    text = json.dumps(g, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 20 + len(text) + len(rest)) + struct.pack("<II", len(text), 0x4E4F534A) + text + rest)
    print("CHECK clips", [(a["name"], len(a["channels"])) for a in g["animations"]])


if __name__ == "__main__":
    for a in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]:
        if a in PEOPLE:
            crew(a)
        elif a == "eva":
            eva()
