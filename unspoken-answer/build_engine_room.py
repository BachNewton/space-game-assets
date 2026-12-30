"""Builds the engine room of the Unspoken Answer: the aft end of the drive core, brought indoors.

Run:  python ../tools/run_blender.py build_engine_room.py [picture names]      (after build_character.py)

Writes unspoken_answer_engine_room.blend/.glb and renders 62 and 63. Metres; origin on the lower floor, forward is -Y.
The room lies just behind the bulkhead of the coil chamber, on the same axis: the core comes through the wall inside its
cage, and three coils repeat the lopsided five-sided outline of the big ones outside. An iris of five plates closes the end.
Heat leaves to port through the coolant loops, power leaves aft along the bus bars to the main engines.
The part above "ROOM KIT END" (panelled room, doors, rails, crew, checks) is also used by build_medical_bay.py.
"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "build_ship.py"), encoding="utf8") as f:
    exec(f.read().split("# ======================== KIT END")[0])
SELVANE_GUEST = True
with open(os.path.join(HERE, "build_character.py"), encoding="utf8") as f:
    exec(f.read().split("# ======================== SHARED END")[0])
from mathutils.bvhtree import BVHTree


def panelled(planes, cell, tones, openings=()):
    """A closed room given by its planes, with plates facing inward, beams on the folds and lights along the upper ones."""
    room = Shell(planes, 0, .3, .25, cell)
    for name, p, w, h in openings:
        room.carve(name, p, w, h)
    flip = R(180, "X")
    for name, fc in room.facets.items():
        bm = bmesh.new()
        for pts, _ in fc.pieces:
            inner = [(x, -y) for x, y in pts][::-1]
            poly(bm, [fc.fr @ flip @ Vector((*p, -.012)) for p in inner], SHADOW)
            c, h = ((1.0, 1.0), .012) if name == "Floor" else (cell, .03)
            plates(bm, fc.fr @ flip, inner, -.012, h, c, .025, tones.get(name, PLUM))
        finish(bm, f"Room_{name}", root)
    bm = bmesh.new()
    for key, (p, q, _, _) in room.edges.items():
        a, b_ = key
        fr = basis(q - p, -(room.n[a] + room.n[b_]).normalized(), (p + q) / 2)
        ln = (q - p).length
        box(bm, fr @ T(0, 0, .03), (ln, .20, .14), BLACK)
        if min(p.z, q.z) > 2.3:
            box(bm, fr @ T(0, 0, .11), (ln - .5, .035, .03), LIGHT)
    finish(bm, "RoomBeams", root)
    return room


def sliding_door(tag, fr, clip_name="Door_Open", w=1.5, h=2.3, tone=PLUM):
    """Two leaves in a frame. fr: middle of the sill, x along the wall, y away from the room."""
    bm = bmesh.new()
    b = lambda x, y, z, sx, sy, sz, m: box(bm, fr @ T(x, y, z), (sx, sy, sz), m)
    for s in (-1, 1):
        b(s * (w / 2 + .09), 0, h / 2 + .05, .20, .30, h + .1, SILVER)
        b(s * (w / 2 + .23), -.14, 1.35, .08, .06, .9, LIGHT)
    b(0, 0, h + .12, w + .38, .30, .24, SILVER)
    b(0, 0, .02, w, .34, .05, SILVER)
    b(w / 2 + .52, -.08, 1.25, .22, .08, .34, BLACK)
    b(w / 2 + .52, -.13, 1.32, .14, .02, .10, LIGHT)
    for s in (-1, 1):                                # the start of the corridor beyond
        b(s * 1.05, 1.1, 1.3, .1, 2.0, 2.6, PLUM)
    b(0, 1.1, -.03, 2.1, 2.0, .06, BLACK)
    b(0, 1.1, 2.6, 2.1, 2.0, .1, BLACK)
    b(0, 1.1, 2.53, .3, 1.6, .04, CABIN)
    b(0, 2.1, 1.3, 2.1, .08, 2.6, PLUM)
    b(0, 2.05, 1.12, 1.24, .06, 2.24, SILVER)        # a shut pressure door to the rest of the ship
    for s in (-1, 1):
        b(s * .275, 2.01, 1.10, .53, .05, 2.12, BLACK)
        for z in (.4, 1.1, 1.8):
            b(s * .275, 1.98, z, .42, .04, .10, SILVER)
    b(0, 1.98, 2.31, .5, .03, .05, RED)
    finish(bm, f"{tag}_Frame", root)
    for part, m, size in (("End", T(0, 2.09, 1.3), (2.1, .22, 2.6)), ("Left", T(-1.08, 1.1, 1.3), (.15, 2.0, 2.6)), ("Right", T(1.08, 1.1, 1.3), (.15, 2.0, 2.6)), ("Floor", T(0, 1.1, -.1), (2.1, 2.2, .2))):
        collision(f"{tag}_Passage{part}", root, box_points(fr @ m, size))
    for s in (-1, 1):
        ab = "A" if s < 0 else "B"
        track = new_empty(f"{tag}_{ab}_Track", root, fr @ T(s * w / 4, .02, h / 2 + .01), .3)
        bm = bmesh.new()
        box(bm, Matrix(), (w / 2 - .01, .10, h - .02), tone)
        for z in (-.35, -.12, .12, .35):
            box(bm, T(0, 0, z * h), (w / 2 - .15, .14, .10), SILVER)
        box(bm, T(-s * (w / 4 - .07), 0, 0), (.05, .15, 1.2), LIGHT)
        leaf = finish(bm, f"{tag}_{ab}", track)
        collision(f"{tag}_{ab}", leaf, box_points(Matrix(), (w / 2 - .01, .14, h - .02)))
        keys(clip_name, leaf, "location", [(1, (0, 0, 0)), (5, (0, 0, 0)), (35, (s * (w / 2 - .01), 0, 0))])


def railing(bm, points, light=True):
    """Posts, a hand rail 1 m up, a mid rail and a light along the deck edge."""
    for a, b_ in zip(points, points[1:]):
        a, b_ = Vector(a), Vector(b_)
        n = max(1, round((b_ - a).length / 1.1))
        for i in range(n + 1):
            p = a.lerp(b_, i / n)
            rod(bm, p, p + Z * 1.0, .020, SILVER, 6)
        rod(bm, a + Z * 1.0, b_ + Z * 1.0, .026, SILVER, 8)
        rod(bm, a + Z * .5, b_ + Z * .5, .014, SILVER, 6)
        d = b_ - a
        if light and abs(d.z) < .01:
            box(bm, basis(d, Z, (a + b_) / 2 - Z * .06), (d.length, .10, .05), LIGHT)
        collision(f"Rail_{len([o for o in bpy.data.objects if o.name.startswith('Collision_Rail')]) + 1:02d}", root,
                  [p + Vector((dx, dy, h)) for p in (a, b_) for h in (0, 1.02) for dx in (-.03, .03) for dy in (-.03, .03)])


solid = lambda name, x0, x1, y0, y1, z0, z1: collision(name, root, [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])


def write_out(name):
    """Unwraps, exports and reports. Returns everything, the rest pose and the visible meshes."""
    everything = [root, *root.children_recursive]
    unwrap(everything)
    bpy.context.view_layer.update()
    rest = {o: o.matrix_basis.copy() for o in everything}
    for c in CLIPS:
        make_track(c, rest)
    scene.frame_start, scene.frame_end = 1, max(round(ks[-1][0]) for v in CLIPS.values() for _, _, ks, _ in v)
    export(name, everything, rest)
    seen = [o for o in everything if o.type == "MESH" and not o.name.startswith(("Collision_", "Trigger_"))]
    print("TRIANGLES", count_tris(seen), "materials", len({m.name for o in seen for m in o.data.materials}), "clips", clip_lengths())
    for o in everything:
        if o.name.startswith(("Collision_", "Trigger_")):
            o.hide_render = True
    return everything, rest, seen


PEOPLE = []


def load_crew():
    with bpy.data.libraries.load(os.path.join(HERE, "selvane_crew.blend")) as (src, dst):
        dst.objects = [n for n in src.objects if n in ("SelvaneRig", "SelvaneCrew", "SelvaneHead")]
    return next(o for o in dst.objects if o.type == "ARMATURE"), [o for o in dst.objects if o.type == "MESH"]


def person_at(m, turns, drop=0.0):
    rig = CREW0[0].copy()
    rig.animation_data_clear()
    scene.collection.objects.link(rig)
    body = [o.copy() for o in CREW0[1]]              # body and head
    for o in body:
        scene.collection.objects.link(o)
        o.parent, o.modifiers["Armature"].object = rig, rig
    rig.matrix_world = m
    pose(rig, turns, None, (0, 0, drop))
    PEOPLE.append((rig, body))
    return rig


def tree_of(obs):
    deps, vs, fs = bpy.context.evaluated_depsgraph_get(), [], []
    for o in obs:
        ev = o.evaluated_get(deps)
        me = ev.to_mesh()
        n0 = len(vs)
        vs += [ev.matrix_world @ v.co for v in me.vertices]
        fs += [tuple(i + n0 for i in p.vertices) for p in me.polygons]
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(vs, fs)


def walk_test(rest, clips, routes, half=.32, tall=1.85):
    """Moves an upright person-sized box along each route and names what it meets, in the mesh and in the collision shapes."""
    show(rest, *clips)
    for o in rest:                                   # muted tracks only count once the objects are marked as changed
        o.update_tag()
    scene.frame_set(1)
    scene.frame_set(scene.frame_end)
    bpy.context.view_layer.update()
    for name, pts in routes.items():
        found = {}
        for kind in ("mesh", "collision"):
            obs = [o for o in root.children_recursive if o.type == "MESH" and not o.name.startswith("Trigger_") and (o.name.startswith("Collision_") == (kind == "collision"))]
            for a, b_ in zip(pts, pts[1:]):
                a, b_ = Vector(a), Vector(b_)
                n = max(1, round((b_ - a).length / .25))
                for i in range(n + 1):
                    p = a.lerp(b_, i / n) + Z * (.24 + tall / 2)          # steps up to 24 cm are fine
                    fr = T(*p)
                    q = box_points(fr, (half * 2, half * 2, tall - .24))
                    lo, hi = min(q, key=lambda v: v.x + v.y + v.z), max(q, key=lambda v: v.x + v.y + v.z)
                    probe = BVHTree.FromPolygons(q, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
                    for o in obs:
                        t = CACHE.setdefault(o.name, tree_of([o]))
                        if probe.overlap(t):
                            found[f"{kind}:{o.name}"] = tuple(round(c, 1) for c in p)
        print("WALK", name, "CLEAR" if not found else "BLOCKED", found)


CACHE = {}


def take(name, eye, at, lens, frame, *clips):
    asked = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if asked and name not in asked:
        return
    show(REST, *clips)
    scene.frame_set(1 if frame > 1 else 2)
    scene.frame_set(frame)
    cam.data.lens, cam.data.clip_start = lens, .03
    eye, at = Vector(eye), Vector(at)
    cam.matrix_world = basis((at - eye).cross(Z), eye - at, eye)
    render(name)


def desk(bm, e, w, seed, tall=.98):
    """A standing console: angled keys and two screens. The operator stands on its +Y side."""
    loft(bm, [[e @ Vector((x, y, z)) for x, y in ((-w / 2 + c, -.24), (w / 2 - c, -.24), (w / 2 - c, .10 + d), (-w / 2 + c, .10 + d))] for z, c, d in ((0, .10, -.05), (.12, .10, -.05), (tall - .10, 0, .10))], PLUM)
    top = e @ T(0, -.02, tall) @ R(18, "X")
    box(bm, top, (w, .52, .05), BLACK)
    r = random.Random(seed)
    n = int(w / .062) - 2
    for i in range(3):
        for j in range(n):
            box(bm, top @ T(-w / 2 + .10 + j * .062, -.18 + i * .065, .032), (.046, .048, .018), LIGHT if r.random() < .25 else SILVER if r.random() < .5 else BLACK, False)
    k = max(1, round(w / .8))
    for i in range(k):
        x = -w / 2 + (i + .5) * w / k
        box(bm, top @ T(x, .12, .030), (w / k - .10, .22, .012), GLASS)
        for j in range(6):
            box(bm, top @ T(x - .05, .04 + j * .032, .040), ((w / k - .3) * (.3 + .7 * r.random()), .012, .006), CABIN if r.random() < .3 else LIGHT, False)


# ======================== ROOM KIT END ========================
root = new_empty("UnspokenAnswerEngineRoom", None, size=1)
SHIP = Vector((1.1, 25.5, -4.2))                     # where this room's origin lies inside the ship; same axes
new_empty("Ship_Origin", root, T(*-SHIP), 2, "ARROWS")
WX, Y0_, Y1_, TOP, UP = 5.3, -5.6, 5.6, 9.0, 3.1     # half width, bulkhead, rear wall, ceiling, gallery height
AX, AZ = 1.98, 4.41                                  # the drive axis: the same line as in the coil chamber
ROOM = {"Floor": ((0, 0, -1), (0, 0, 0)), "Ceiling": ((0, 0, 1), (0, 0, TOP)), "Front": ((0, -1, 0), (0, Y0_, 0)), "Rear": ((0, 1, 0), (0, Y1_, 0)),
        "Port": ((1, 0, 0), (WX, 0, 0)), "Stbd": ((-1, 0, 0), (-WX, 0, 0)), "StbdSlope": ((-1, 0, .85), (-WX, 0, 7.6))}
DOOR_X = -2.2
room = panelled(ROOM, (2.4, 1.6), {"Floor": BLACK, "Ceiling": BLACK, "Front": BLACK, "Rear": PLUM},
                [("Rear", (DOOR_X, Y1_, 1.16), 1.5, 2.3), ("Rear", (DOOR_X, Y1_, UP + 1.16), 1.5, 2.3)])
sliding_door("DoorLower", T(DOOR_X, Y1_, 0))
sliding_door("DoorUpper", T(DOOR_X, Y1_, UP))

# ---- hull frames and ceiling beams
bm = bmesh.new()
add = lambda x, y, z, sx, sy, sz, m, rot=Matrix(): box(bm, T(x, y, z) @ rot, (sx, sy, sz), m)
for y in (-3.1, -.9, 1.7, 3.9):
    add(WX - .10, y, TOP / 2, .22, .30, TOP, BLACK)
    add(-WX + .10, y, 3.8, .22, .30, 7.6, BLACK)
    d = Vector((1.19, 0, 1.4))
    box(bm, basis(d, (1, 0, -.85), Vector((-WX + .66, y, 8.27))), (d.length, .30, .22), BLACK)
    add(.6, y, TOP - .12, 9.4, .30, .24, BLACK)
    for x in (-2.6, 4.4):
        add(x, y + .9, TOP - .08, 1.3, .18, .06, CABIN)
finish(bm, "RoomFrames", root)

# ================================================================ the core
A_ = [(8.44, 3.21), (8.21, -3.38), (-.90, -5.84), (-15.76, -.14), (0, 6.16)]         # the coil outline outside, seen from its axis
B_ = [(7.56, 2.61), (7.38, -2.72), (-.85, -4.95), (-13.43, -.13), (.02, 5.25)]       # the same, .85 m deeper


def outline(depth, y, k=.34):
    u = (depth - 3.4) / .85
    return [Vector((AX + (a[0] + (b_[0] - a[0]) * u) * k, y, AZ + (a[1] + (b_[1] - a[1]) * u) * k)) for a, b_ in zip(A_, B_)]


def coil(bm, d_out, d_in, y, half, mat, bevel=.10):
    c = bevel / .34
    sect = [(d_out + c, -half), (d_out, -half + bevel), (d_out, half - bevel), (d_out + c, half), (d_in - c, half), (d_in, half - bevel), (d_in, -half + bevel), (d_in - c, -half)]
    loops = [outline(d, y + dy) for d, dy in sect]
    for a, b_ in zip(loops, loops[1:] + loops[:1]):
        bridge(bm, b_, a, mat)


axis = lambda y: Vector((AX, y, AZ))
COILS = [-4.3, -2.2, -.1]
END = 1.45                                           # the iris closes the core here
bm = bmesh.new()
for y in COILS:
    coil(bm, 3.65, 4.85, y, .42, BLACK)
    for dy in (-.50, .50):
        coil(bm, 3.85, 4.70, y + dy, .09, SILVER, .03)
for y0, y1 in zip([Y0_] + COILS, COILS + [.95]):     # longerons and bracing, as in the chamber
    P, Q = outline(4.3, y0), outline(4.3, y1)
    for i in range(5):
        rod(bm, P[i], Q[i], .10, SILVER, 8)
        if y1 < .9:
            rod(bm, P[i] + Y * .45, Q[(i + 1) % 5] - Y * .45, .045, SILVER, 6)
for y in COILS:                                      # radial emitters pointing at the core
    P = outline(4.8, y)
    for i in range(5):
        for u in (.3, .7):
            p = P[i].lerp(P[(i + 1) % 5], u)
            if (axis(y) - p).length > 1.55:
                turned(bm, basis(Y, axis(y) - p, p), ((-.05, .15), (.14, .15), (.20, .09), (.38, .06)), SILVER, 8)
for y in (.95,):
    coil(bm, 4.0, 4.7, y, .14, PLUM, .04)
finish(bm, "Core_Coils", root)
bm = bmesh.new()
turned(bm, basis(X, Y, axis(Y0_)), ((-.02, 2.05), (.10, 2.05), (.22, 1.85), (.34, 1.62), (.60, 1.62), (.60, 1.30)), SILVER, 20, False)      # bulkhead collar
for i in range(20):
    a = 2 * math.pi * i / 20
    turned(bm, basis(X, Y, axis(Y0_ + .10) + Vector((math.cos(a), 0, math.sin(a))) * 1.95), ((0, .05), (.05, .05), (.06, .03)), BLACK, 6)
for i in range(5):
    a = 2 * math.pi * i / 5
    o = Vector((math.cos(a), 0, math.sin(a))) * 1.15
    rod(bm, axis(Y0_ + .3) + o, axis(1.0) + o, .07, SILVER, 8)
for y in np.arange(-4.9, .9, .70):
    turned(bm, basis(X, Y, axis(float(y))), ((-.06, 1.06), (-.06, 1.24), (.06, 1.24), (.06, 1.06), (-.06, 1.06)), SILVER, 20, False)
turned(bm, basis(X, Y, axis(1.0)), ((-.05, 1.12), (-.05, 1.62), (.10, 1.74), (.34, 1.74), (.44, 1.62), (.44, 1.36), (.30, 1.30), (.0, 1.12), (-.05, 1.12)), PLUM, 20, False)
for i in range(5):                                   # clamps round the iris housing
    a = 2 * math.pi * (i + .5) / 5 + math.pi / 2
    box(bm, basis(Vector((-math.sin(a), 0, math.cos(a))), Vector((math.cos(a), 0, math.sin(a))), axis(1.20) + Vector((math.cos(a), 0, math.sin(a))) * 1.76), (.42, .40, .12), SILVER)
    box(bm, basis(Vector((-math.sin(a), 0, math.cos(a))), Vector((math.cos(a), 0, math.sin(a))), axis(1.20) + Vector((math.cos(a), 0, math.sin(a))) * 1.84), (.24, .10, .05), LIGHT)
finish(bm, "Core_Cage", root)

IDLE_F, CHARGE_F, STOP_F, WARN_F = 181, 121, 121, 121


def pulse(ob, idle, charge, stop, warn, rest):
    """The four clips of one part of the machine, all starting from the running state."""
    ch = "scale"
    keys("Core_Idle", ob, ch, [(1, rest)] + idle + [(IDLE_F, rest)])
    keys("Core_Charge", ob, ch, [(1, rest)] + charge)
    keys("Core_Shutdown", ob, ch, [(1, rest)] + stop)
    keys("Core_Breach_Warning", ob, ch, [(1, rest)] + warn + [(WARN_F, rest)])


heart = new_empty("Core_Heart", root, T(*axis(-2.0)), .5)
bm = bmesh.new()
turned(bm, R(-90, "X"), ((-3.5, .75), (-2.4, .92), (0, 1.0), (2.4, .92), (3.0, .75), (3.25, .35)), DRIVE, 24)
glow = finish(bm, "Core_HeartGlow", heart, Matrix.Diagonal((.55, 1, .55, 1)))
w_ = lambda s, l=1: (s, l, s)
pulse(glow, [(46, w_(.62)), (91, w_(.55)), (136, w_(.62))], [(30, w_(.50)), (90, w_(.95)), (105, w_(1.0)), (121, w_(.98))],
      [(20, w_(.60)), (60, w_(.30)), (90, w_(.12)), (121, w_(.03, .9))],
      [(t, w_(v)) for t, v in ((12, .85), (20, .40), (34, .92), (44, .50), (58, .98), (66, .42), (80, .90), (92, .50), (106, .80))], w_(.55))
for i, y in enumerate(COILS):                        # light rises out of the coil faces, bow to stern
    e = new_empty(f"Core_Band_{i + 1}", root, T(*axis(y)), .5)
    bm = bmesh.new()
    coil(bm, 3.60, 4.90, y, .17, DRIVE, .02)
    bm.transform(T(*-axis(y)))
    dim, full, off = (1.0, .5, 1.0), (1.03, 1.5, 1.03), (.98, .02, .98)
    band = finish(bm, f"Core_BandGlow_{i + 1}", e, Matrix.Diagonal((*dim, 1)))
    t0 = i * 12
    pulse(band, [(20 + t0, dim), (34 + t0, full), (60 + t0, dim), (110 + t0, dim), (124 + t0, full), (150 + t0, dim)],
          [(10 + i * 6, dim), (20 + i * 6, full), (32 + i * 6, dim), (50 + i * 6, full), (62 + i * 6, dim), (84 + i * 5, full), (121, full)],
          [(30 + i * 18, full), (44 + i * 18, off), (121, off)], [(t + i * 5, v) for t in (10, 40, 70) for t, v in ((t, full), (t + 12, off))], dim)
petal = []
for i in range(5):                                   # iris plates: closed 0, running 32, charging 78 degrees
    a = 2 * math.pi * i / 5 + math.pi / 2
    out_ = Vector((math.cos(a), 0, math.sin(a)))
    fr = Matrix((*[Vector(v) for v in zip(*[(-out_).cross(Y), -out_, Y])],)).to_4x4()
    fr.translation = axis(END) + out_ * 1.30
    piv = new_empty(f"Core_Iris_{i + 1}_Hinge", root, fr, .2)
    bm = bmesh.new()
    hw = 1.30 * math.tan(math.pi / 5) - .02
    tri = lambda z, c: [Vector(p) for p in ((-hw + c, .0 + c * .6, z), (hw - c, .0 + c * .6, z), (0, 1.27 - c * 1.6, z))]
    loft(bm, [tri(-.05, 0), tri(.02, 0), tri(.06, .10)], PLUM)
    loft(bm, [tri(.055, .22), tri(.085, .24)], BLACK)
    box(bm, T(0, .30, .10), (.62, .04, .03), LIGHT)
    rod(bm, (-hw * .8, -.02, 0), (hw * .8, -.02, 0), .055, SILVER, 10)
    leaf = finish(bm, f"Core_Iris_{i + 1}", piv)
    run = math.radians(32)
    leaf.rotation_euler = (run, 0, 0)
    g = lambda deg: (math.radians(deg), 0, 0)
    keys("Core_Idle", leaf, "rotation_euler", [(1, g(32)), (91, g(36)), (IDLE_F, g(32))])
    keys("Core_Charge", leaf, "rotation_euler", [(1, g(32)), (20 + i * 3, g(32)), (80 + i * 3, g(78)), (CHARGE_F, g(78))])
    keys("Core_Shutdown", leaf, "rotation_euler", [(1, g(32)), (30 + i * 5, g(32)), (75 + i * 5, g(0)), (STOP_F, g(0))])
    keys("Core_Breach_Warning", leaf, "rotation_euler", [(1, g(32))] + [(12 + t * 12 + i * 2, g(52 if t % 2 else 20)) for t in range(8)] + [(WARN_F, g(32))])
bm = bmesh.new()                                     # quench rods: they hang above the core on latches and need no power to fall
for y in (-3.25, -1.15):
    for s in (-1, 1):
        x = AX + s * .45
        turned(bm, T(x, y, 7.05), ((0, .20), (.10, .24), (1.70, .24), (1.80, .20)), PLUM, 12)
        turned(bm, T(x, y, 6.95), ((0, .14), (.12, .14)), SILVER, 12)
        rod(bm, (x, y, 8.80), (x, y, TOP - .1), .12, SILVER, 10)
        box(bm, T(x, y - .25, 8.0), (.10, .03, .9), LIGHT)
finish(bm, "Core_QuenchHousings", root)
for n, (y, s) in enumerate((y, s) for y in (-3.25, -1.15) for s in (-1, 1)):
    e = new_empty(f"Core_QuenchRod_{n + 1}_Rest", root, T(AX + s * .45, y, 7.0), .2)
    bm = bmesh.new()
    turned(bm, Matrix(), ((-.25, .03), (-.12, .08), (1.4, .08)), SILVER, 10)
    rod_ = finish(bm, f"Core_QuenchRod_{n + 1}", e)
    keys("Core_Shutdown", rod_, "location", [(1, (0, 0, 0)), (24 + n * 6, (0, 0, 0)), (38 + n * 6, (0, 0, -1.32)), (STOP_F, (0, 0, -1.32))])

# ---- warning beacons: hidden red lamps that swell only in the breach clip, and turning shades
for n, (x, y, z) in enumerate(((-3.0, 5.3, UP + 3.1), (4.6, 5.3, UP + 3.1), (-4.9, -2.0, UP + 3.0), (4.9, -2.0, 7.4), (-3.4, 5.3, 2.65))):
    into = Vector((0, -1, 0)) if y > 5 else Vector((-1 if x > 0 else 1, 0, 0))
    e = new_empty(f"WarningLamp_{n + 1}", root, basis(Z.cross(into), into, (x, y, z)), .2)
    bm = bmesh.new()
    turned(bm, Matrix(), ((-.25, .17), (.02, .17), (.04, .14)), BLACK, 12)
    finish(bm, f"WarningLamp_{n + 1}_Base", e)
    bm = bmesh.new()
    turned(bm, Matrix(), ((.0, .13), (.12, .11), (.18, .05)), RED, 12)
    lamp_ = finish(bm, f"WarningLamp_{n + 1}_Glow", e, Matrix.Diagonal((.4, .4, .4, 1)))
    lo, hi = (.4, .4, .4), (1.5, 1.5, 1.5)
    keys("Core_Breach_Warning", lamp_, "scale", [(1, lo)] + [(t, v) for t0 in range(8, 110, 28) for t, v in ((t0, hi), (t0 + 14, lo))] + [(WARN_F, lo)])
    bm = bmesh.new()
    for a in (0, math.pi):
        loft(bm, [[Vector((.20 * math.cos(a + t), .20 * math.sin(a + t), z_)) for t in (-.6, -.2, .2, .6)] + [Vector((.18 * math.cos(a + t), .18 * math.sin(a + t), z_)) for t in (.6, .2, -.2, -.6)] for z_ in (0, .24)], SILVER)
    shade = finish(bm, f"WarningLamp_{n + 1}_Shade", e)
    keys("Core_Breach_Warning", shade, "rotation_euler", [(1 + k * 30, (0, 0, k * math.pi)) for k in range(5)], "LINEAR")

# ================================================================ coolant to port, power aft
bm = bmesh.new()
for i, y in enumerate(COILS):                        # each coil has its own loop to a heat exchanger on the port wall
    P = outline(3.62, y)
    for k, (c, z_, r_) in enumerate(((P[0], 7.2, .13), (P[1], 1.9, .13))):
        q = c + Vector((.05, 0, 0))
        pipe(bm, [q, q + Vector((.16, 0, .1 if k == 0 else -.1)), Vector((5.02, y, z_ - (.5 if k == 0 else -.5))), Vector((5.02, y, z_))], r_, SILVER if k == 0 else PLUM, 10)
        turned(bm, basis(Y, X, q - X * .08), ((-.05, .20), (.10, .20), (.12, .16)), BLACK, 12)
for y in COILS:                                      # finned exchangers, low and high
    for z in (.95, 7.9):
        box(bm, T(4.86, y, z), (.60, 1.5, 1.5 if z < 2 else 1.3), BLACK)
        for j in range(9):
            box(bm, T(4.53, y - .64 + j * .16, z), (.10, .05, 1.36 if z < 2 else 1.15), SILVER)
        box(bm, T(4.50, y, z + (.72 if z < 2 else -.62)), (.06, 1.3, .05), LIGHT)
rod(bm, (4.96, -5.4, .42), (4.96, 2.4, .42), .16, PLUM, 12)     # headers that carry the heat to the radiators under the belly
rod(bm, (4.96, -5.4, 8.62), (4.96, 2.4, 8.62), .16, SILVER, 12)
pipe(bm, [(4.96, 2.4, .42), (4.96, 2.9, .42), (4.96, 2.9, -.1)], .16, PLUM, 12)
for x in (3.2, 4.3):                                 # coolant pumps
    e = T(x, 2.35, 0)
    box(bm, e @ T(0, 0, .10), (.9, 1.0, .20), BLACK)
    turned(bm, e @ T(0, 0, .20), ((0, .34), (.45, .34), (.52, .28), (.80, .28), (.88, .16)), PLUM, 14)
    turned(bm, e @ T(0, 0, .42), ((0, .37), (.08, .37)), SILVER, 14)
    pipe(bm, [e @ Vector((0, .30, .42)), e @ Vector((0, .52, .42)), e @ Vector((0, .52, 1.2)), e @ Vector((.5 if x < 4 else .55, .52, 1.2))], .09, SILVER, 10)
    box(bm, e @ T(0, -.36, .62), (.26, .04, .14), LIGHT)
finish(bm, "CoolantLoops", root)
bm = bmesh.new()
for k in range(3):                                   # bus bars: from the coils up and aft through the rear wall
    x = .35 + k * .55
    for y in COILS:
        p = outline(3.62, y)[4]
        pipe(bm, [p + Vector((-.25 + k * .1, -.2 + k * .2, 0)), Vector((x, y - .2 + k * .2, 8.10)), Vector((x, y - .2 + k * .2, 8.42))], .05, SILVER, 6)
    box(bm, T(x, .15, 8.48), (.16, 10.9, .12), SILVER)
    for y in (-4.8, -2.0, .6, 2.8, 5.0):
        turned(bm, T(x, y, 8.54), ((0, .07), (.04, .10), (.08, .07), (.12, .10), (.16, .07), (.30, .07)), BLACK, 8)
box(bm, T(.90, 5.5, 8.48), (1.9, .30, .60), PLUM)
finish(bm, "PowerBusBars", root)

# ================================================================ gallery, stair and stations
SX0, SX1 = -5.2, -3.85                               # the walkway along the starboard wall
GY = 3.0                                             # front edge of the aft gallery
bm = bmesh.new()
for x0, x1, y0, y1 in ((SX0, SX1, -5.5, GY), (-5.2, 5.2, GY, 5.5)):
    add((x0 + x1) / 2, (y0 + y1) / 2, UP - .09, x1 - x0, y1 - y0, .14, BLACK)
    nx, ny = max(1, round((x1 - x0) / .8)), max(1, round((y1 - y0) / .8))
    for i in range(nx):
        for j in range(ny):
            add(x0 + (i + .5) * (x1 - x0) / nx, y0 + (j + .5) * (y1 - y0) / ny, UP - .01, (x1 - x0) / nx - .04, (y1 - y0) / ny - .04, .02, PLUM if (i * 3 + j) % 5 else BLACK)
    solid(f"Gallery_{'Side' if x1 < 0 else 'Aft'}", x0, x1, y0, y1, UP - .16, UP)
for x in (-3.9, .2, 3.4):                            # posts and knees below the gallery
    add(x, GY + .12, (UP - .16) / 2, .16, .16, UP - .16, SILVER)
    rod(bm, (x, GY + .12, UP - .8), (x, GY + .9, UP - .16), .05, SILVER, 6)
for y in (-4.6, -2.4, -.2):
    rod(bm, (-5.2, y, UP - .9), (SX1 + .1, y, UP - .16), .06, SILVER, 6)
STEPS, TREAD, TX0, TX1 = 14, .27, -3.72, -2.62       # stair from the aft gallery down toward the bow
for j in range(STEPS):
    z = UP * (1 - (j + 1) / (STEPS + 1))
    add((TX0 + TX1) / 2, GY - (j + .5) * TREAD, z - .02, TX1 - TX0, TREAD + .02, .05, SILVER)
    add((TX0 + TX1) / 2, GY - (j + 1) * TREAD, z - .005, TX1 - TX0 - .3, .02, .03, LIGHT)
low_y = GY - STEPS * TREAD
for x in (TX0 - .03, TX1 + .03):
    a, b_ = Vector((x, GY, UP - .10)), Vector((x, low_y, .06))
    box(bm, basis(b_ - a, (0, -.5, 1), (a + b_) / 2), ((b_ - a).length, .06, .26), SILVER)
collision("Stair", root, [(x, y, z) for x in (TX0, TX1) for y, z in ((GY, UP), (low_y, .05), (GY, 0))])
railing(bm, [(SX1 - .04, -5.45, UP), (SX1 - .04, GY - .05, UP)])
railing(bm, [(TX1 + .10, GY + .04, UP), (5.15, GY + .04, UP)])
railing(bm, [(TX1 + .10, GY + .04, UP), (TX1 + .10, low_y, 0)])
finish(bm, "Gallery", root)


bm = bmesh.new()                                     # main control: straight behind the iris, with the hand shut-off beside it
MAIN = T(AX, 3.62, UP)
desk(bm, MAIN, 1.9, 5)
QX = AX + 1.62
Q = T(QX, 3.62, UP)
box(bm, Q @ T(0, 0, .55), (.62, .44, 1.10), BLACK)
box(bm, Q @ T(0, .23, .55), (.50, .02, .90), PLUM)
for z in (.16, .94):
    for j in range(5):
        box(bm, Q @ T(-.22 + j * .11, .245, z) @ R(35, "Y"), (.045, .012, .12), LIGHT)
finish(bm, "ControlStation", root)
hub = new_empty("Core_QuenchHandle_Pivot", root, Q @ T(0, .02, 1.12), .2)      # one long lever: pull it down and the rods fall
bm = bmesh.new()
rod(bm, (-.22, 0, 0), (.22, 0, 0), .06, SILVER, 12)
for x in (-.15, .15):
    rod(bm, (x, 0, 0), (x, 0, .52), .024, SILVER, 8)
rod(bm, (-.24, 0, .52), (.24, 0, .52), .034, RED, 10)
lever = finish(bm, "Core_QuenchHandle", hub)
lever.rotation_euler = (math.radians(14), 0, 0)
keys("Core_Shutdown", lever, "rotation_euler", [(1, g(14)), (6, g(14)), (22, g(-82)), (STOP_F, g(-82))])
bm = bmesh.new()                                     # lower floor: a second station, hand wheels, tools and spares
LOW = T(-.4, 1.95, 0)
desk(bm, LOW, 1.3, 9)
for j, y in enumerate((-4.6, -3.7)):                 # valves that close each coolant loop by hand
    w = basis(Y, X, (-1.9 - j * 0, y, 1.10))
    box(bm, T(-2.15, y, .55), (.40, .46, 1.1), BLACK)
    w = basis(Y, -X, (-2.38, y, 1.0))
    turned(bm, w, ((-.05, .05), (.12, .05), (.14, .03)), SILVER, 10)
    ring_ = [w @ Vector((.24 * math.cos(2 * math.pi * k / 16), .24 * math.sin(2 * math.pi * k / 16), .10)) for k in range(17)]
    pipe(bm, ring_, .022, SILVER, 6)
    for k in range(3):
        rod(bm, w @ Vector((0, 0, .10)), ring_[k * 5 + 1], .014, SILVER, 6)
    pipe(bm, [(-2.15, y, 1.1), (-2.15, y, 1.55), (-1.5, y, 1.9), (AX - .9, y, 2.1)], .09, PLUM, 10)
finish(bm, "LowerStation", root)
bm = bmesh.new()
for i, x in enumerate((.2, 1.15, 2.1, 3.05, 4.0)):   # parts racks under the gallery
    add(x + .3, 5.20, 1.05, .90, .60, 2.10, SHADOW)
    for s in (-1, 1):
        add(x + .3 + s * .43, 4.90, 1.05, .05, .05, 2.10, SILVER)
    for j in range(5):
        z = .12 + j * .45
        add(x + .3, 5.12, z, .84, .70, .04, SILVER)
        if j == 4:
            continue
        kind = (i + j) % 4
        if kind == 0:                                # spare emitters
            for k in range(3):
                turned(bm, T(x + .06 + k * .24, 4.98, z + .02), ((0, .09), (.14, .09), (.20, .055), (.33, .04)), SILVER, 10)
        elif kind == 1:                              # parts boxes
            for k in range(2):
                add(x + .10 + k * .40, 4.98, z + .16, .36, .34, .27, PLUM)
                add(x + .10 + k * .40, 4.80, z + .18, .16, .02, .05, LIGHT if k else SILVER)
        elif kind == 2:                              # coils of cable
            for k in range(2):
                turned(bm, T(x + .10 + k * .40, 4.98, z + .02), ((0, .07), (.0, .17), (.22, .17), (.22, .07)), BLACK if k else PLUM, 14)
        else:                                        # breathing sets
            for k in range(4):
                turned(bm, T(x + .02 + k * .19, 4.96, z + .02), ((0, .07), (.26, .07), (.31, .03), (.36, .03)), PLUM if k % 2 else SILVER, 10)
B = T(-4.55, 1.2, 0)                                 # tool bench below the side gallery
box(bm, B @ T(0, 0, .86), (.80, 2.6, .08), SILVER)
for y in (-1.1, 0, 1.1):
    box(bm, B @ T(0, y, .41), (.66, .70, .82), PLUM if y else BLACK)
    for z in (.24, .50, .72):
        box(bm, B @ T(.34, y, z), (.02, .56, .03), SILVER)
box(bm, T(-5.12, 1.2, 1.62), (.05, 2.5, .95), BLACK)
rt = random.Random(4)
for k in range(9):                                   # tools held by clips on the board
    y, ln = .12 + k * .27, .26 + .30 * rt.random()
    rod(bm, (-5.05, y, 1.98 - ln), (-5.05, y, 1.98), .016, SILVER, 6)
    box(bm, T(-5.05, y, 1.98 - ln), (.04, .10 if k % 3 else .16, .07), SILVER if k % 2 else PLUM)
turned(bm, B @ T(.05, .55, .90), ((0, .12), (.05, .12), (.10, .09), (.26, .09), (.32, .05)), PLUM, 14)
box(bm, B @ T(.0, -.55, .97), (.34, .46, .14), BLACK)
box(bm, B @ T(.10, -.55, 1.05), (.10, .34, .02), LIGHT)
finish(bm, "PartsAndTools", root)

# ================================================================ markers and collision
IN = lambda x, y, z, yaw=0: T(x, y, z) @ R(yaw, "Z")
new_empty("Entry_01", root, IN(DOOR_X, Y1_ - .5, UP), .4, "ARROWS")
new_empty("Entry_02", root, IN(DOOR_X, Y1_ - .5, 0), .4, "ARROWS")
for n, (what, m) in enumerate((("CoreControl", IN(AX - .2, 4.22, UP)), ("CoreShutOff", IN(QX, 4.22, UP)), ("LowerControl", IN(-.4, 2.52, 0)), ("CoolantValves", IN(-3.0, -4.15, 0, 90)), ("Tools", IN(-3.72, 1.2, 0, -90)), ("Parts", IN(2.4, 4.35, 0, 180)))):
    new_empty(f"Interact_{n + 1:02d}_{what}", root, m, .4, "ARROWS")
new_empty("Stand_01", root, IN(AX - .2, 4.22, UP), .4, "ARROWS")
new_empty("Stand_02", root, IN(-.4, 2.52, 0), .4, "ARROWS")
solid("Floor", -WX, WX, Y0_, Y1_ + 2.1, -.2, 0)
solid("CorridorUpper", DOOR_X - 1, DOOR_X + 1, Y1_, Y1_ + 2.1, UP - .16, UP)
solid("Wall_Port", WX - .02, WX + .2, Y0_, Y1_, 0, TOP)
solid("Wall_Stbd", -WX - .2, -WX, Y0_, Y1_, 0, 7.6)
solid("Wall_Front", -WX, WX, Y0_ - .2, Y0_, 0, TOP)
solid("Wall_RearA", -WX, DOOR_X - .75, Y1_, Y1_ + .2, 0, TOP)
solid("Wall_RearB", DOOR_X + .75, WX, Y1_, Y1_ + .2, 0, TOP)
solid("Wall_RearMid", DOOR_X - .75, DOOR_X + .75, Y1_, Y1_ + .2, 2.3, UP - .16)
solid("Wall_RearTop", DOOR_X - .75, DOOR_X + .75, Y1_, Y1_ + .2, UP + 2.3, TOP)
solid("Ceiling", -WX, WX, Y0_, Y1_, TOP, TOP + .2)
collision("Core", root, outline(3.62, Y0_) + outline(3.62, .5))
collision("CoreEnd", root, [axis(y) + Vector((1.85 * math.cos(a), 0, 1.85 * math.sin(a))) for y in (.5, 1.5) for a in (2 * math.pi * k / 10 for k in range(10))])
solid("Exchangers", 4.45, WX, -5.1, .75, 0, 1.75)
solid("Pumps", 2.75, 4.8, 1.85, 2.95, 0, 1.3)
solid("ControlDesk", AX - .95, AX + .95, 3.36, 3.86, UP, UP + 1.08)
solid("ShutOff", QX - .31, QX + .31, 3.4, 3.86, UP, UP + 1.15)
solid("LowerDesk", -1.05, .25, 1.70, 2.20, 0, 1.08)
solid("Valves", -2.6, -1.95, -4.9, -3.4, 0, 1.3)
solid("Parts", .05, 4.8, 4.75, 5.55, 0, 2.15)
solid("Bench", -4.95, -4.15, -.1, 2.5, 0, .92)
for n, x in enumerate((-3.9, .2, 3.4)):
    solid(f"Post_{n + 1}", x - .08, x + .08, GY + .04, GY + .20, 0, UP - .16)

ALL, REST, seen = write_out("unspoken_answer_engine_room.glb")

# ================================================================ presentation
LIGHTS, cam = space_scene()
for o in LIGHTS:
    o.data.energy = 0
for p, e_, c in (((-2.6, 2.2, 8.2), 520, None), ((4.2, 3.9, 8.0), 420, None), ((-2.8, -3.0, 8.2), 420, None), ((AX, 2.9, AZ), 260, (1, .30, .55)), ((AX, -1.2, 1.2), 300, (1, .30, .55)),
                 ((-1.5, -3.3, 6.4), 260, (1, .30, .55)), ((1.0, 4.2, 2.7), 130, None), ((-4.3, .8, 2.7), 110, None), ((-.6, -.6, 2.0), 90, None), ((DOOR_X, Y1_ + 1, UP + 2.2), 40, None), ((DOOR_X, Y1_ + 1, 2.2), 40, None)):
    lamp("Room lamp", p, e_ * (1.0 if c else 2.2), c or (1, .86, .74), .5)
CREW0 = load_crew()
hands = lambda fwd=-74, out=30: {"upper_arm_L": [(Y, out), (X, -18)], "upper_arm_R": [(Y, -out), (X, -18)], "forearm_L": [(X, fwd)], "forearm_R": [(X, fwd)]}
person_at(IN(AX - .2, 4.22, UP), merged(stand(), **hands(-70), head=[(X, 6)]))
person_at(IN(-4.5, -.9, UP, 72), merged(stand(1, 6), upper_arm_R=[(Y, -28), (X, -10)], forearm_R=[(X, -40)]))
person_at(IN(-3.55, 1.0, 0, -90), merged(stand(), **hands(-66), head=[(X, 14)]))
person_at(IN(-.4, 2.52, 0), merged(stand(), **hands(-70), head=[(X, 10)]))
bpy.context.view_layer.update()
walk_test(REST, ("Door_Open", "Core_Charge"), {
    "upper door to main control": [(DOOR_X, 4.6, UP), (AX - .2, 4.5, UP), (4.4, 4.6, UP)],
    "side gallery": [(-4.55, 4.6, UP), (-4.55, -4.9, UP)],
    "stair": [(-3.17, 4.2, UP), (-3.17, 3.05, UP), (-3.17, low_y - .1, .1), (-3.17, low_y - .7, 0)],
    "lower door to stair, bench and valves": [(DOOR_X, 4.6, 0), (DOOR_X, 3.6, 0), (-1.75, 2.6, 0), (-1.75, -1.6, 0), (-3.2, -1.7, 0), (-3.2, -4.3, 0)],
    "lower floor to the parts": [(DOOR_X, 3.9, 0), (2.4, 4.0, 0)]})
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "unspoken_answer_engine_room.blend"))
take("62_engine_room", (-4.55, 5.2, 6.75), (1.35, -.6, 3.0), 17, 60, "Core_Idle")
take("63_engine_core", (-2.6, 4.9, 4.75), (AX + .1, .2, 4.35), 22, 112, "Core_Charge")
take("test_lower", (-4.6, -5.0, 1.75), (1.5, 2.5, 2.2), 17, 60, "Core_Idle")
take("test_breach", (AX, 5.3, UP + 1.75), (AX - .2, 0, 4.4), 18, 23, "Core_Breach_Warning")
take("test_stop", (AX - 1.6, 5.3, UP + 1.75), (AX + .2, 0, 4.6), 18, 121, "Core_Shutdown")
print("BUILD OK")
