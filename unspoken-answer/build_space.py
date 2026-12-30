"""Builds what the Veiled Assembly leaves out in the dark: a derelict, a beacon and two satellites.

Run:  python ../tools/run_blender.py build_space.py [derelict beacon satellites]     (after build_ship.py and build_damage.py exist)

Writes space/derelict.glb, space/beacon.glb, space/satellite_a.glb, space/satellite_b.glb and renders 33 to 35.
  Derelict     "Half a Word", 46 m: a listening sloop two generations older than the Unspoken Answer. One way in: Entry_01.
  Beacon       "Overheard", 13 m: a closed spindle that opens three blades to pulse. Interact_01 is its service panel.
  Satellite A  "Ear to the Wall", 19 m: listens. Three folding blades shade nested receiver horns.
  Satellite B  "Go-Between", 8 m: passes messages by narrow light beam and swings its lamp heads to the next in line.
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "build_ship.py"), encoding="utf8") as f:
    SHIP_SOURCE = f.read()
with open(os.path.join(HERE, "build_damage.py"), encoding="utf8") as f:
    DAMAGE_SOURCE = f.read()
exec(SHIP_SOURCE.split("# ======================== KIT END")[0])
exec("#" + SHIP_SOURCE.split("- energy: textures and force fields")[1].split("# ---------------------------------------------------------------- hull geometry")[0])
exec(SHIP_SOURCE.split("# -------- SHARED AIRLOCK")[1].split("# -------- END SHARED AIRLOCK")[0])
exec("MATS += [" + DAMAGE_SOURCE.split("MATS += [")[1].split("# ======================== SHARED CUT END")[0])
MATS.append(material("Bleached composite", (.115, .092, .118), .25, .72))
OLD = len(MATS) - 1
FROST = soot_material("Frost", 61, 1.6, 0, (.34, .38, .44), .16)


def age_plates(obs, seed, keep, gone=.15, bent=.14):
    """Years of neglect: some plates have come away and show the ribs beneath, others have sprung at one edge."""
    q, lost, sprung = random.Random(seed), 0, 0
    for ob in obs:
        kind = [MATS.index(m) for m in ob.data.materials]
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)     # each plate becomes one island
        bm.normal_update()
        seen, plates_ = set(), []
        for f0 in bm.faces:
            if f0 in seen:
                continue
            part, todo = [], [f0]
            seen.add(f0)
            while todo:
                f = todo.pop()
                part.append(f)
                for e in f.edges:
                    for g in e.link_faces:
                        if g not in seen:
                            seen.add(g)
                            todo.append(g)
            face = max(part, key=lambda f: f.calc_area())
            if len(part) < 9 and .8 < face.calc_area() < 9 and kind[face.material_index] in (OLD, PLUM, BLACK) and any(kind[f.material_index] == SHADOW for f in part):
                plates_.append((part, face))
        ribs = []
        for part, face in plates_:
            c, n = face.calc_center_median(), face.normal.copy()
            if keep(ob.matrix_world @ c):
                continue
            roll = q.random()
            e = max(face.edges, key=lambda e: e.calc_length())
            ax = (e.verts[1].co - e.verts[0].co).normalized()
            fr = basis(ax, n, c - n * .01)
            span = lambda k: max(abs((v.co - c).dot(fr.col[k].xyz)) for v in face.verts)
            if roll < gone:
                ribs.append((fr, span(0) * .82, span(1) * .82))
                bmesh.ops.delete(bm, geom=part, context="FACES")
                lost += 1
            elif roll < gone + bent:
                verts = {v for f in part for v in f.verts}
                hinge = min(verts, key=lambda v: (v.co - c).dot(fr.col[1].xyz)).co.copy()
                rot = T(*hinge) @ Matrix.Rotation(math.radians(q.uniform(4, 11)), 4, ax) @ T(*-hinge)
                for v in verts:
                    v.co = rot @ v.co
                sprung += 1
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.shade_smooth()
        ob.data.set_sharp_from_angle(angle=math.radians(33))
        if not ribs:
            continue
        bm = bmesh.new()
        for fr, a, b in ribs:
            for k in range(3):
                box(bm, fr @ T(0, (k - 1) * b * .75, .0), (a * 2, .09, .13), SILVER)
            for k in range(2):
                box(bm, fr @ T((k - .5) * a, 0, -.01), (.14, b * 2, .08), TORN)
            if q.random() < .5:
                rod(bm, fr @ Vector((-a, b * .35, .05)), fr @ Vector((a * .3, b * .35, .05)), .035, BLACK, 6)
        finish(bm, f"BareRibs_{ob.name}", ob.parent, ob.matrix_basis.copy())
    print("AGED plates", len(plates_), "lost", lost, "sprung", sprung)


os.makedirs(os.path.join(HERE, "space"), exist_ok=True)
ASKED = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOTS = {}


def deliver(name, top):
    """Unwraps, bakes the clips, exports and reports one model."""
    obs = [top, *top.children_recursive]
    unwrap(obs)
    bpy.context.view_layer.update()
    rest = {o: o.matrix_basis.copy() for o in obs}
    for c in [c for c, v in CLIPS.items() if v[0][0] in rest]:
        make_track(c, rest)
    export(f"space/{name}.glb", obs, rest)
    seen = [o for o in obs if o.type == "MESH" and not o.name.startswith(("Collision_", "Trigger_"))]
    p = bounds(seen)
    print("ITEM", name, "tris", count_tris(seen), "size", [round(max(v[i] for v in p) - min(v[i] for v in p), 1) for i in range(3)],
          "materials", len({m.name for o in seen for m in o.data.materials}), "clips", {c: round(max(k[-1][0] for _, _, k, _ in v)) for c, v in CLIPS.items() if v[0][0] in rest})
    for o in obs:
        if o.name.startswith(("Collision_", "Trigger_")):
            o.hide_render = True
    ROOTS[name] = (top, obs, rest, seen)


def slab_blade(bm, fr, outline, thick, chamfer, mat, under=SHADOW):
    """An armoured blade lying in fr's x-y plane with a chamfered edge."""
    inner = inset(outline, chamfer)
    A, B, C = [[fr @ Vector((*p, z)) for p in q] for q, z in ((inner, -thick), (outline, -thick * .4), (inner, 0))]
    bridge(bm, A, B, under)
    bridge(bm, B, C, SILVER)
    poly(bm, A[::-1], under)
    plates(bm, fr, inset(outline, chamfer * 1.15) or inner, 0, thick * .12, (2.6, 1.6), .06, mat)
    poly(bm, C, SHADOW)


def fin_radiator(bm, fr, lx, ly):
    box(bm, fr @ T(0, 0, .04), (lx, ly, .08), SILVER, False)
    n = int((lx - .2) / .16)
    for i in range(n):
        box(bm, fr @ T((i - (n - 1) / 2) * .16, 0, .15) @ R(20, "Y"), (.03, ly - .16, .20), PLUM, False)
    for s in (-1, 1):
        box(bm, fr @ T(0, s * ly * .24, .09), (lx - .24, .06, .03), LIGHT, False)


# ================================================================ the derelict
def derelict():
    top = new_empty("HalfAWord", None, size=4)
    DK = .55
    cell = (3.4, 2.2)
    HULL_ = {"TopPort": ((.55, -.05, 1), (0, 0, 5.4)), "TopStbd": ((-.38, -.05, 1), (0, 0, 4.4)), "FlankPort": ((1, -.07, -.05), (6.0, 0, 0)), "FlankStbd": ((-1, -.05, .10), (-8.3, 0, 0)),
             "BellyPort": ((.45, -.04, -1), (0, 0, -4.9)), "BellyStbd": ((-.42, -.05, -1), (0, 0, -3.9)), "BowPort": ((1, -.62, .12), (2.6, -17.5, 0)), "BowStbd": ((-.55, -1, .30), (-3, -18, 0)),
             "Chin": ((.05, -1, -1.2), (0, -18.5, -1.5)), "Stern": ((.06, 1, -.12), (0, 17, 0))}
    hull = Shell(HULL_, .7, 1.2, DK, cell)
    FIN = {"Fore": ((-.25, -1, 1.7), (-1.5, -4, 5.0)), "Aft": ((.1, 1, .55), (0, 11, 5)), "Port": ((1, -.16, .55), (.9, 0, 5)), "Stbd": ((-1, -.10, .75), (-4.6, 0, 4.6)), "Roof": ((.16, -.10, 1), (-1.5, 3, 7.3)), "Base": ((0, 0, -1), (0, 0, 2.6))}
    fin = Shell(FIN, .6, 1.0, DK, cell, skip=("Base",))
    CELL_ = cell
    crew_airlock(top, 0, hull, "FlankPort", (6.0, 2.0, .2), end=False)
    rm = ROOMS["Airlock_01"]
    in_hull, in_fin = (lambda p: hull.inside(p, -.15)), (lambda p: fin.inside(p, -.15))
    tones = {n: OLD if i % 3 else PLUM for i, n in enumerate(HULL_)}
    hull.build(top, "Hull", tones, False, in_fin)
    fin.build(top, "Fin", {n: OLD for n in FIN}, False, in_hull)
    hull.joints(top, "JointFrames_Hull", in_fin, lambda a, b: {a, b} == {"FlankPort", "BellyPort"})
    fin.joints(top, "JointFrames_Fin", in_hull, lambda a, b: False)

    # the old drive: bare coil rings round the tail, from before the Assembly learned to hide them
    bm = bmesh.new()
    hexa_ = lambda w, h, y, r=1.0: [Vector((-.6 + x * w * r, y, .2 + z * h * r)) for x, z in ((1, .35), (.55, 1), (-.5, 1), (-1, .30), (-.55, -1), (.5, -1))]
    for i, y in enumerate((18.6, 21.0, 23.4)):
        w, h = 6.6 - i * .9, 4.6 - i * .6
        loft(bm, [hexa_(w, h, y), hexa_(w, h, y + .7), hexa_(w, h, y + .7, .84), hexa_(w, h, y, .84), hexa_(w, h, y)], SILVER if i != 1 else TORN, False)
        loft(bm, [hexa_(w, h, y + .2, .83), hexa_(w, h, y + .5, .83), hexa_(w, h, y + .5, .80), hexa_(w, h, y + .2, .80), hexa_(w, h, y + .2, .83)], DEAD, False)
    for x, z in ((1, .35), (.55, 1), (-.5, 1), (-1, .30), (-.55, -1), (.5, -1)):
        rod(bm, (-.6 + x * 5.3, 16.2, .2 + z * 3.6), (-.6 + x * 4.0, 24.4, .2 + z * 2.7), .22, SILVER, 8)
        for y, w in ((18.9, 1.0), (21.3, .87), (23.7, .74)):
            rod(bm, (-.6 + x * 1.7, y, .2 + z * 1.4), (-.6 + x * 5.7 * w, y, .2 + z * 3.95 * w), .14, SILVER, 6)
    turned(bm, basis(X, Y, (-.6, 16.4, .2)), ((0, 2.2), (6, 1.9), (7.4, 2.4), (8.6, 2.0), (8.6, 1.5), (7.0, .8)), BLACK, 14)
    finish(bm, "OldDrive", top)
    bm = bmesh.new()                                 # two small sublight engines, one with its shutter hanging
    for s in (-1, 1):
        e = basis(X, Y, (-.6 + s * 4.4, 16.6, -1.6))
        turned(bm, e, ((0, .8), (.8, .85), (1.5, 1.05), (1.5, .92), (.7, .55), (.4, .2)), SILVER, 14, False)
        turned(bm, e, ((.30, .1), (.36, .6)), DEAD, 14)
    # the listening mast, broken at a joint, and its horn
    rod(bm, (-1.6, 3, 6.4), (-1.6, 3, 10.6), .22, SILVER, 8)
    a = Vector((-1.6, 3, 10.6))
    b = a + Vector((-3.6, -1.6, -.9))
    rod(bm, a, b, .18, TORN, 8)
    turned(bm, basis(X, (b - a), b), ((0, .4), (.4, .7), (1.6, 1.5), (1.6, 1.4), (.5, .5), (.2, .1)), PLUM, 16, False)
    pipe(bm, [a, a + Vector((.2, .5, -1.4)), a + Vector((-.3, .9, -3.6))], .05, BLACK, 6)
    for y in (3.0, 4.2):
        rod(bm, (-1.6, 3, 9.6), (-.9 if y < 4 else -2.4, y + 2, 6.7), .05, SILVER, 6)
    r3 = random.Random(8)
    for f, p in (("TopPort", (2.5, -7, 3)), ("TopStbd", (-3, 11, 3)), ("FlankStbd", (-7, 7, 0)), ("BellyPort", (2.5, 5, -3))):      # patches from old repairs
        e = hull.frame(f, p)
        box(bm, e @ T(0, 0, .05) @ R(r3.uniform(-8, 8), "Z"), (r3.uniform(1.4, 2.4), r3.uniform(1, 1.6), .10), SILVER if r3.random() < .5 else PLUM, False)
    fin_radiator(bm, hull.frame("BellyStbd", (-3, 6, -3)), 3.4, 1.9)
    for f, p, m in (("TopPort", (5.4, -4, 2), RED), ("TopStbd", (-6.6, -4, 2), GREEN)):
        turned(bm, hull.frame(f, p), ((0, .30), (.10, .30), (.10, .18), (.03, .15)), DEAD, 10)
    finish(bm, "OldFittings", top)

    # ---- inside: the corridor opens into the listening room, where the crew left in the middle of things
    b_ = lambda x, y, z, sx, sy, sz, m, rot=Matrix(): box(bm, rm @ T(x, y, z) @ rot, (sx, sy, sz), m)
    C1 = 6.9
    L, W, H = 4.6, 3.0, 2.7                          # depth, half width, height of the room
    bm = bmesh.new()
    b_(0, C1 + L / 2, -.05, W * 2, L, .10, BLACK)
    b_(0, C1 + L / 2, H + .05, W * 2, L, .10, SHADOW)
    for s in (-1, 1):
        b_(s * (W + .05), C1 + L / 2, H / 2, .10, L, H, PLUM)
        b_(s * (W + 1.0) / 2, C1, H / 2, W - 1.0, .10, H, PLUM)
        for y in (.2, 1.6, 3.0, 4.4):
            b_(s * (W - .05), C1 + y, H / 2, .12, .12, H, SILVER)
    b_(0, C1, 2.60, 2.0, .10, .28, PLUM)
    b_(0, C1 + L + .05, H / 2, W * 2, .10, H, PLUM)
    for s, dx in ((-1, 0), (1, .2)):                 # two booths back to back with this trade's habits already in them
        b_(s * 1.55 + dx, C1 + 3.7, .72, 1.5, .55, .06, PLUM)
        b_(s * 1.55 + dx, C1 + 4.2, 1.15, 1.4, .06, .75, GLASS, R(8, "X"))
        for j in range(5):
            b_(s * 1.55 + dx - .5 + j * .25, C1 + 3.65, .77, .16, .22, .04, DEAD if (j + s) % 3 else LIGHT)
        seat = rm @ T(s * 1.55 + dx + (.5 if s > 0 else 0), C1 + 2.75, 0) @ R(35 if s > 0 else 0, "Z")
        box(bm, seat @ T(0, 0, .40), (.5, .5, .10), SHADOW)
        box(bm, seat @ T(0, -.24, .80), (.5, .10, .75), SHADOW)
        box(bm, seat @ T(0, 0, .18), (.12, .12, .36), SILVER)
    b_(-2.55, C1 + 1.5, .45, .7, 1.9, .9, BLACK)     # bunk, open locker, spilled record cases
    b_(-2.55, C1 + 1.5, .95, .66, 1.8, .12, PLUM)
    b_(2.65, C1 + 1.3, 1.0, .5, .9, 2.0, BLACK)
    b_(2.20, C1 + .75, 1.0, .5, .05, 1.9, SILVER, R(25, "Z"))
    aisle = lambda x: math.copysign(max(abs(x), .85), x)     # nothing lies in the way down the middle
    for j in range(7):
        b_(aisle(r3.uniform(-1.4, 1.6)), C1 + r3.uniform(.8, 2.4), r3.choice((.10, .10, .10, 1.9)), .30, .22, .16, r3.choice((SILVER, PLUM, LIGHT if j == 0 else BLACK)), R(r3.uniform(0, 90), "Z") @ R(r3.uniform(0, 40), "X"))
    b_(0, C1 + 2.3, H - .06, .3, 3.0, .06, DEAD)
    b_(-1.6, C1 + 4.45, 2.3, .8, .05, .05, DEAD)     # the emergency lamp, long dead
    pipe(bm, [rm @ Vector(p) for p in ((2.6, C1 + .3, 2.45), (2.6, C1 + 2.4, 2.45), (2.2, C1 + 3.0, 1.7))], .05, SILVER, 6)
    pipe(bm, [rm @ Vector(p) for p in ((-2.8, C1 + .3, 2.5), (-2.8, C1 + 4.4, 2.5))], .07, PLUM, 6)
    finish(bm, "ListeningRoom", top)
    for o in top.children_recursive:                 # every lamp went out long ago
        if o.type == "MESH":
            swap_lights(o, 1.1, 5, {m.name.split(".")[0] for m in (MATS[LIGHT], MATS[CABIN], MATS[RED], MATS[GREEN])})
    # the hatch hangs open, so do the inner doors: this is the one way in
    bpy.context.view_layer.update()
    for c in [c for c in CLIPS if c.startswith("Airlock_01")]:
        for ob, ch, ks, _ in CLIPS.pop(c):
            v = ks[-1][1] if "Inner" in c else tuple(k * .82 for k in ks[-1][1])
            setattr(ob, ch, v)
    entry = next(o for o in top.children_recursive if o.name == "Airlock_01")
    entry.name = "Entry_01"
    bpy.context.view_layer.update()
    age_plates([o for o in top.children_recursive if o.type == "MESH" and o.name.startswith(("Hull_", "Fin_"))], 4, lambda p: ((rm.inverted() @ p) - Vector((0, 0, 1.2))).length < 3.2)
    solids = [o for o in top.children_recursive if o.type == "MESH" and not o.name.startswith(("Collision_", "Trigger_", "Airlock", "ListeningRoom"))]
    bpy.context.view_layer.update()
    breach(top, "Breach_Bow", hull.facets["TopPort"], (2.6, -10.5, 3.6), 2.3, solids, 71, deep=3.4, shell=hull, cold=True)
    breach(top, "Breach_Quarter", hull.facets["TopPort"], (3.4, 11.5, 3), 1.7, solids, 72, deep=2.8, shell=hull, cold=True)
    for i, (f, p, w, h, a) in enumerate((("TopPort", (3.0, 6.5, 3), 9, 3, .4), ("FlankPort", (6, -6, 0), 8, 2.4, .1), ("TopStbd", (-4, 5, 3), 9, 3.2, 1.0))):
        soot(top, f"Scar_{i + 1}", hull.facets[f], p, w, h, SOOT_SCAR, a)
    for i, (sh, f, p, w, h, a) in enumerate(((hull, "TopPort", (3.6, -2.5, 3), 11, 6, .2), (hull, "TopPort", (3.0, 13.5, 3), 8, 6, 1.2), (hull, "BowPort", (4, -16, 1), 7, 5, .5), (hull, "FlankPort", (6, 9.5, 1), 12, 4, .1),
                                             (hull, "FlankPort", (6, -8, 1), 9, 4, -.2), (hull, "TopStbd", (-4, -8, 3), 13, 6, .4), (fin, "Port", (.5, 3, 6), 9, 4, .3), (hull, "BellyStbd", (-3, -3, -3), 12, 6, .2))):
        soot(top, f"Frost_{i + 1}", sh.facets[f], p, w, h, FROST, a)
    clear_rooms(rm, ("JointFrames_",))
    room_box = (rm, (-W, W, C1 - .15, C1 + L, 0, H))
    hollow("Hull", top, hull, lock_rooms(rm) + [room_box])
    collision("Fin", top, [p for _, p in fin.verts])
    collision("OldDrive", top, hexa_(6.6, 4.6, 16.5) + hexa_(4.8, 3.4, 25.0))
    trigger("Trigger_Entry_01", top, rm @ T(0, .4, 1.25), (2.0, 2.4, 2.4))
    new_empty("Interact_01", top, rm @ T(1.55, C1 + 3.65, 1.0), .4, "ARROWS")
    print("ROOM INSIDE HULL", all(hull.inside(rm @ Vector((x, y, z)), .15) for x in (-W, W) for y in (C1, C1 + L) for z in (0, H)))
    deliver("derelict", top)
    return rm


# ================================================================ the beacon
def beacon():
    top = new_empty("Overheard", None, size=2)
    tri = lambda r, z, tw=0, k=.34: [Vector((r * math.cos(math.radians(a + tw)), r * math.sin(math.radians(a + tw)), z)) for c in (90, 210, 330) for a in (c - 60 * k, c + 60 * k)]
    bm = bmesh.new()
    loft(bm, [tri(.35, -6.6), tri(1.25, -4.6), tri(1.65, -2.2), tri(1.35, .2)], PLUM)
    loft(bm, [tri(1.42, .2), tri(1.42, .5), tri(1.15, .5), tri(1.15, .2)], SILVER, False)
    loft(bm, [tri(.62, .2), tri(.50, 4.6)], BLACK)   # the core that the blades hide
    for z in (1.2, 2.1, 3.0, 3.9):
        loft(bm, [tri(.70, z), tri(.80, z + .12), tri(.80, z + .3), tri(.66, z + .42)], SILVER, False)
    loft(bm, [tri(.72, 4.6), tri(.95, 5.0), tri(.20, 6.4)], PLUM)
    for c in (30, 150, 270):                         # corner keels with grab rails, small thrusters, radiators between
        a = math.radians(c)
        d = Vector((math.cos(a), math.sin(a), 0))
        f = basis(Z.cross(d), d, d * 1.36 + Vector((0, 0, -1.4)))
        box(bm, f @ T(0, -.6, 0), (.10, 3.6, .24), SILVER)
        for s in (-1, 1):
            rod(bm, f @ Vector((s * .42, -1.8, .16)), f @ Vector((s * .42, .9, .16)), .028, SILVER, 6)
            for y in (-1.8, -.45, .9):
                rod(bm, f @ Vector((s * .42, y, -.1)), f @ Vector((s * .42, y, .16)), .022, SILVER, 6)
        e = basis(Z.cross(d), d, d * 1.0 + Vector((0, 0, -4.9)))
        turned(bm, e, ((-.25, .16), (.05, .16), (.22, .24), (.22, .20), (.06, .08)), SILVER, 10, False)
        turned(bm, e, ((.05, .02), (.07, .08)), DRIVE, 8)
    for c in (90, 210, 330):
        a = math.radians(c)
        d = Vector((math.cos(a), math.sin(a), 0))
        f = basis(Z.cross(d), d + Z * .06, d * 1.52 + Vector((0, 0, -2.2)))
        if c == 330:                                 # the service side: panel, screen, hand holds and a foot bar
            box(bm, f @ T(0, .1, .03), (1.10, 1.6, .10), SILVER)
            box(bm, f @ T(0, .1, .07), (.98, 1.48, .08), BLACK)
            box(bm, f @ T(0, .45, .12), (.70, .42, .04), GLASS)
            for i in range(7):
                box(bm, f @ T(-.27 + i * .09, .45, .145), (.05, .08 + .2 * ((i * 5) % 7) / 7, .01), LIGHT, False)
            for i in range(4):
                box(bm, f @ T(-.27 + i * .18, -.02, .13), (.11, .11, .06), LIGHT if i == 2 else SILVER)
            for s in (-1, 1):
                rod(bm, f @ Vector((s * .66, -.5, .20)), f @ Vector((s * .66, .75, .20)), .028, SILVER, 6)
                for y in (-.5, .75):
                    rod(bm, f @ Vector((s * .66, y, -.05)), f @ Vector((s * .66, y, .20)), .022, SILVER, 6)
            rod(bm, f @ Vector((-.5, -1.15, .22)), f @ Vector((.5, -1.15, .22)), .03, SILVER, 6)
            for s in (-1, 1):
                rod(bm, f @ Vector((s * .5, -1.15, -.15)), f @ Vector((s * .5, -1.15, .22)), .025, SILVER, 6)
            new_empty("Interact_01", top, basis(f.col[0].xyz * -1, Z, f @ Vector((0, .1, .25))) if False else exhaust_matrix(f @ Vector((0, .1, .25)), d), .5, "ARROWS")
        else:
            fin_radiator(bm, f, 1.0, 2.0)
    finish(bm, "BeaconBody", top)
    for i, c in enumerate((30, 150, 270)):           # three blades fold shut over the core
        a = math.radians(c)
        d = Vector((math.cos(a), math.sin(a), 0))
        h = new_empty(f"BeaconBlade{i + 1}_Pivot", top, basis(Z.cross(d), d, d * 1.30 + Vector((0, 0, .55))), .4)      # x sideways, y up, z out
        bm = bmesh.new()
        slab_blade(bm, Matrix(), [(-1.05, 0), (1.05, 0), (1.30, 1.5), (.30, 5.9), (-.18, 5.9), (-1.30, 1.5)], .20, .12, PLUM if i else BLACK)
        for y in (.9, 2.1, 3.3):
            w = 1.0 - y * .16
            box(bm, T(0, y, -.24), (w * 1.7, .08, .10), SILVER)
        box(bm, T(0, 2.4, -.24), (.09, 4.0, .08), LIGHT)
        for s in (-1, 1):
            rod(bm, (s * .8 - .18, 0, -.05), (s * .8 + .18, 0, -.05), .09, SILVER, 8)
        ob = finish(bm, f"BeaconBlade{i + 1}", h)
        lean = 13
        collision(f"BeaconBlade{i + 1}", ob, [Vector((x, y, z)) for x, y in ((-1.05, 0), (1.05, 0), (1.3, 1.5), (.3, 5.9), (-.18, 5.9), (-1.3, 1.5)) for z in (-.25, .05)])
        ang = lambda g: (math.radians(g), 0, 0)      # turning about x: positive tips the top inwards or outwards, chosen below
        s_ = 1 if (Matrix.Rotation(.2, 3, "X") @ Vector((0, 5, 0))).z > 0 else -1
        ob.rotation_euler = ang(-lean * s_)
        keys("Beacon_Pulse", ob, "rotation_euler", [(1, ang(-lean * s_)), (30, ang(26 * s_)), (62, ang(26 * s_)), (110, ang(-lean * s_)), (151, ang(-lean * s_))])
    for j, z in enumerate((1.55, 2.45, 3.35, 4.25)):
        e = new_empty(f"BeaconLamp{j + 1}_Mount", top, T(0, 0, z + .12), .2)
        bm = bmesh.new()
        loft(bm, [tri(.72, -.16), tri(.86, 0), tri(.72, .16)], DRIVE)
        ob = finish(bm, f"BeaconLamp{j + 1}", e)
        dim = (.72, .72, .3)
        ob.scale = dim
        keys("Beacon_Pulse", ob, "scale", [(1, dim), (28 + j * 5, dim), (34 + j * 5, (1.12, 1.12, 1.2)), (52 + j * 5, dim), (151, dim)])
    collision("BeaconBody", top, tri(.35, -6.6) + tri(1.65, -2.2) + tri(1.42, .5) + tri(.95, 5) + tri(.2, 6.4))
    trigger("Trigger_Interact_01", top, bpy.data.objects["Interact_01"].matrix_basis.copy() @ T(0, -1.0, 0), (2.4, 2.4, 3.0))
    deliver("beacon", top)


def exhaust_matrix(p, d):
    """-Y points along d, +Z stays up."""
    d = Vector(d).normalized()
    x = (-d).cross(Z).normalized()
    m = Matrix((x, -d, x.cross(-d))).transposed().to_4x4()
    m.translation = p
    return m


# ================================================================ satellite A listens
def satellite_a():
    top = new_empty("EarToTheWall", None, size=2)
    BUS = {"Fore": ((0, -1, .15), (0, -2.6, 0)), "Aft": ((0, 1, .1), (0, 3.4, 0)), "Port": ((1, .1, .35), (1.7, 0, 0)), "Stbd": ((-1, .1, .35), (-1.7, 0, 0)), "Top": ((0, .06, 1), (0, 0, 1.5)), "Belly": ((.1, 0, -1), (0, 0, -1.5))}
    bus = Shell(BUS, .16, .22, .18, (1.7, 1.1))
    bus.build(top, "Bus", {"Port": PLUM, "Stbd": PLUM, "Top": PLUM})
    bus.joints(top, "JointFrames_Bus")
    bm = bmesh.new()
    nose = basis(X, -Y, (0, -2.6, 0))                # the horns look forward
    turned(bm, nose, ((-.4, 1.3), (.5, 1.3), (.7, 1.05), (1.4, 1.05)), SILVER, 20)
    for x, y, r, z in ((0, 0, 1.75, 1.1), (1.9, .9, .95, 1.5), (-1.9, -.8, .95, 1.5), (-1.5, 1.6, .75, 1.6), (1.6, -1.55, .75, 1.6)):
        e = nose @ T(x, y, z)
        turned(bm, e, ((-.5, r * .20), (.0, r * .28), (.5, r * .5), (1.0, r), (1.02, r * .95), (.52, r * .42), (.1, r * .10)), PLUM, 22, False)
        turned(bm, e, ((.98, r * 1.04), (1.05, r * 1.04), (1.05, r * .95)), SILVER, 22, False)
        turned(bm, e, ((.1, r * .10), (.95, r * .07), (1.0, r * .16), (1.08, r * .05)), SILVER, 10)
        turned(bm, e, ((.49, r * .46), (.52, r * .40)), LIGHT, 22, False)
        if x or y:
            rod(bm, nose @ Vector((x * .35, y * .35, .5)), nose @ Vector((x, y, z - .4)), .09, SILVER, 8)
    # power: a small reactor held away from the electronics on a truss, behind a shadow shield
    turned(bm, basis(X, Y, (0, 3.4, 0)), ((0, .8), (.5, .8), (.7, .3)), SILVER, 14)
    for k in range(3):
        a = math.tau * k / 3
        p, q = Vector((.6 * math.cos(a), 3.6, .6 * math.sin(a))), Vector((.45 * math.cos(a), 8.6, .45 * math.sin(a)))
        rod(bm, p, q, .06, SILVER, 6)
        for j in range(5):
            b = math.tau * (k + 1) / 3
            r0, r1 = .6 - .03 * j, .6 - .03 * (j + 1)
            rod(bm, (r0 * math.cos(a), 3.6 + j, r0 * math.sin(a)), (r1 * math.cos(b), 4.6 + j, r1 * math.sin(b)), .035, SILVER, 6)
    turned(bm, basis(X, Y, (0, 8.5, 0)), ((0, 1.25), (.25, 1.25), (.35, .7), (.6, .7), (.7, .95), (2.2, .95), (2.6, .5)), BLACK, 12)
    for j in range(3):
        turned(bm, basis(X, Y, (0, 9.35 + j * .5, 0)), ((0, .97), (.06, 1.02), (.14, 1.02), (.2, .97)), DRIVE, 12, False)
    for k in range(4):
        f = R(45 + 90 * k, "Y") @ T(.0, 6.2, .62)
        fin_radiator(bm, f @ R(90, "Z"), 2.6, 1.1) if k % 2 else None
    for s in (-1, 1):
        for y in (-1.4, 2.4):
            e = bus.frame("Port" if s > 0 else "Stbd", (s * 1.7, y, -.6))
            turned(bm, e, ((0, .16), (.10, .16), (.26, .22), (.26, .18), (.10, .07)), SILVER, 10, False)
    finish(bm, "ListenerBody", top)
    for i, c in enumerate((90, 210, 330)):           # three long blades shade the horns from other people's radar
        a = math.radians(c)
        d = Vector((math.cos(a), 0, math.sin(a)))
        fr = basis(-Y, d, Vector((0, -1.6, 0)) + d * 2.0)              # x forward, y sideways, z outward
        h = new_empty(f"ListenerBlade{i + 1}_Pivot", top, fr, .5)
        bm = bmesh.new()
        slab_blade(bm, Matrix(), [(-.2, -1.7), (3.6, -2.5), (8.4 - i * .9, -.5), (8.4 - i * .9, .4), (3.2, 2.3), (-.2, 1.7)], .26, .16, (PLUM, BLACK, PLUM)[i])
        for x in (.9, 2.4, 3.9, 5.4):
            box(bm, T(x, 0, -.32), (.10, 3.3 - .35 * abs(x - 2.4), .14), SILVER)
        box(bm, T(3.2, 0, -.36), (5.4, .10, .10), LIGHT)
        for s in (-1, 1):
            rod(bm, (0, s * 1.2 - .25, -.08), (0, s * 1.2 + .25, -.08), .12, SILVER, 8)
            rod(bm, (.1, s * .8, -.2), (-.6, s * .6, -1.2), .07, SILVER, 6)
        ob = finish(bm, f"ListenerBlade{i + 1}", h)
        collision(f"ListenerBlade{i + 1}", ob, [Vector((x, y, z)) for x, y in ((-.2, -1.7), (3.6, -2.5), (8.4 - i * .9, 0), (3.2, 2.3), (-.2, 1.7)) for z in (-.4, .05)])
        s_ = 1 if (Matrix.Rotation(.2, 3, "Y") @ X).z > 0 else -1
        ang = lambda g: (0, math.radians(g * s_), 0)
        ob.rotation_euler = ang(9)
        keys("Blades_Open", ob, "rotation_euler", [(1, ang(9)), (8 + i * 6, ang(9)), (78 + i * 6, ang(46)), (90, ang(46))])
    collision("ListenerBody", top, [p for _, p in bus.verts] + [Vector((x, -5.0, z)) for x in (-2, 2) for z in (-2, 2)])
    collision("ListenerReactor", top, [Vector((x, y, z)) for x in (-1, 1) for z in (-1, 1) for y in (3.4, 11.1)])
    new_empty("Interact_01", top, exhaust_matrix(bus.frame("Port", (1.7, .4, .3)).translation, X), .5, "ARROWS")
    deliver("satellite_a", top)


# ================================================================ satellite B passes messages on
def satellite_b():
    top = new_empty("GoBetween", None, size=1)
    EGG = {"Fore": ((.1, -1, .4), (0, -1.7, 0)), "Aft": ((0, 1, .25), (0, 1.8, 0)), "Port": ((1, -.12, .3), (1.25, 0, 0)), "Stbd": ((-1, .08, .4), (-1.15, 0, 0)), "Top": ((.12, .1, 1), (0, 0, 1.0)),
           "ChinP": ((.6, -.2, -1), (.3, 0, -1.0)), "ChinS": ((-.6, .1, -1), (-.3, 0, -1.0))}
    egg = Shell(EGG, .12, .18, .15, (1.2, .8))
    egg.build(top, "Relay", {"Port": PLUM, "Top": PLUM, "ChinS": PLUM, "Fore": PLUM})
    egg.joints(top, "JointFrames_Relay")
    bm = bmesh.new()
    rod(bm, (0, 0, .8), (0, 0, 1.9), .16, SILVER, 10)
    for s in (-1, 1):                                # the arm that carries the two lamp heads
        loft(bm, [[Vector((s * x, y, z)) for y, z in ((-w, 1.75 - w), (w, 1.75 - w), (w, 1.75 + w), (-w, 1.75 + w))][::s] for x, w in ((0, .20), (1.6, .13), (2.35, .16))], PLUM)
        box(bm, T(s * 1.1, -.17, 1.75), (1.1, .04, .06), LIGHT)
    for s in (-1, 1):
        f = basis(Y, (s, 0, .1), (s * 1.05, 1.0, -.1))
    fin_radiator(bm, egg.frame("Aft", (0, 1.8, .2)), 1.5, 1.0)
    turned(bm, basis(X, -Z, (0, .2, -1.05)), ((0, .42), (.7, .36), (.8, .5), (2.3, .5), (2.6, .25)), BLACK, 12)      # power cell on a short boom
    for j in range(3):
        turned(bm, basis(X, -Z, (0, .2, -2.0 - j * .42)), ((0, .51), (.05, .55), (.12, .55), (.17, .51)), DRIVE, 12, False)
    for s in (-1, 1):
        for y in (-1.0, 1.1):
            e = egg.frame("Port" if s > 0 else "Stbd", (s * 1.2, y, -.2))
            turned(bm, e, ((0, .09), (.06, .09), (.16, .14), (.16, .11), (.06, .04)), SILVER, 10, False)
    for i in range(3):
        rod(bm, (-.3 + i * .3, .5, 1.0), (-.3 + i * .3, .6, 2.4 + .3 * (i % 2)), .015, SILVER, 6)
    finish(bm, "RelayBody", top)
    for i, s in enumerate((-1, 1)):
        h = new_empty(f"LampHead{i + 1}_Pivot", top, T(s * 2.5, 0, 1.75), .3)
        bm = bmesh.new()
        e = basis(X, -Y)
        oct_ = lambda r, z: [e @ Vector((r * math.cos(math.pi * (k + .5) / 4), r * math.sin(math.pi * (k + .5) / 4), z)) for k in range(8)]
        loft(bm, [oct_(.30, -.75), oct_(.52, -.45), oct_(.60, .3), oct_(.72, .75)], PLUM)
        loft(bm, [oct_(.72, .75), oct_(.80, .80), oct_(.80, 1.0), oct_(.66, 1.0), oct_(.40, .80)], SILVER, False)
        poly(bm, oct_(.41, .81), GLASS)
        turned(bm, e @ T(0, 0, .82), ((0, .16), (.05, .13), (.07, .05)), DRIVE, 12)
        turned(bm, Matrix(), ((-.75, .14), (-.62, .20), (-.5, .20)), SILVER, 10)
        for k in range(3):
            loft(bm, [oct_(.545 + .012 * k, -.35 + k * .22), oct_(.60 + .01 * k, -.32 + k * .22), oct_(.60 + .01 * k, -.26 + k * .22), oct_(.555 + .012 * k, -.23 + k * .22)], SILVER, False)
        ob = finish(bm, f"LampHead{i + 1}", h)
        collision(f"LampHead{i + 1}", ob, oct_(.6, -.75) + oct_(.8, 1.0))
        ob.rotation_euler = (0, 0, math.radians(s * 14))
        g = lambda a, b=0: (math.radians(b), 0, math.radians(a))
        keys("Relay_Track", ob, "rotation_euler", [(1, g(s * 14)), (50, g(s * 14)), (95, g(s * 78, 16)), (165, g(s * 78, 16)), (211, g(s * 14))])
    collision("RelayBody", top, [p for _, p in egg.verts])
    collision("RelayArm", top, [Vector((x, y, z)) for x in (-2.3, 2.3) for y in (-.2, .2) for z in (1.5, 1.95)])
    collision("RelayPower", top, [Vector((x, y, z)) for x in (-.55, .55) for y in (-.35, .75) for z in (-1, -3.7)])
    new_empty("Interact_01", top, exhaust_matrix(egg.frame("Fore", (0, -1.7, 0)).translation, -Y), .4, "ARROWS")
    deliver("satellite_b", top)


rm = derelict()
stamp("derelict")
beacon()
satellite_a()
satellite_b()
stamp("built")

# ================================================================ presentation
LIGHTS, cam = space_scene()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "space", "space_objects.blend"))


def stage(*names):
    for n, (top, obs, rest, _) in ROOTS.items():
        for o in obs:
            o.hide_render = n not in names or o.name.startswith(("Collision_", "Trigger_"))


def play(name, clip_name, frame):
    _, obs, rest, _ = ROOTS[name]
    show(rest, clip_name)
    for o in obs:
        if o.animation_data:
            o.update_tag()
    scene.frame_set(1)
    scene.frame_set(frame)
    bpy.context.view_layer.update()


inner = [lamp("Entry lamp", rm @ Vector((0, 1.9, 2.2)), 160, (1, .72, .5), .4), lamp("Room lamp", rm @ Vector((-1.4, 10.4, 2.2)), 420, (1, .78, .58), .5), lamp("Corridor lamp", rm @ Vector((0, 5, 2.2)), 70, (1, .3, .55), .3)]
if not ASKED or "derelict" in ASKED:
    stage("derelict")
    shoot(cam, LIGHTS, (1, -.72, .62), Z, .92, bounds(ROOTS["derelict"][3]))
    wounds = [lamp("Wound", p, 300, (.70, .82, 1), .5) for p in ((1.8, -10.5, 1.8), (2.6, 11.5, 1.6))]
    render("33_derelict")
    cam.data.lens = 17
    eye, at = rm @ Vector((.9, 7.2, 1.70)), rm @ Vector((-.5, 11.5, .95))
    cam.matrix_world = basis((at - eye).cross(Z), eye - at, eye)
    render("test_derelict_room")
    cam.data.lens = 50
for o in inner:
    o.hide_render = True
if not ASKED or "beacon" in ASKED:
    stage("beacon")
    play("beacon", "Beacon_Pulse", 48)
    shoot(cam, LIGHTS, (.55, -1, .28), Z, .86, bounds(ROOTS["beacon"][3]))
    render("34_beacon")
if not ASKED or "satellites" in ASKED:
    stage("satellite_a", "satellite_b")
    play("satellite_a", "Blades_Open", 90)
    play("satellite_b", "Relay_Track", 110)
    ROOTS["satellite_a"][0].matrix_basis = T(-6.5, 0, 0) @ R(-24, "Z")
    ROOTS["satellite_b"][0].matrix_basis = T(7.2, -7.5, -1.5) @ R(22, "Z")
    bpy.context.view_layer.update()
    shoot(cam, LIGHTS, (.12, -1, .34), Z, .90, bounds(ROOTS["satellite_a"][3]) + bounds(ROOTS["satellite_b"][3]))
    render("35_satellites")
print("BUILD OK")
