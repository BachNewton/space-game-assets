"""Builds three Lorune who don't serve on the crew: a resident of the ship, a townsperson of Firstline, and an elder.

Run:  blender --background --factory-startup --python build_civilians.py [-- --final]
Writes civilians/lorune_resident.glb, lorune_townsperson.glb and lorune_elder.glb with the shared movement clips, ready for build_civilian_pictures.py.
Body, hands and skeleton come from build_character.py, the head from lorune_head.py. Metres, feet on the origin, facing -Y.

resident     Oru, the ship's binder: a long mending apron over an oat work shirt, sleeves turned back
townsperson  Teska, who poles a letter boat along the canals of Firstline: quilted vest, long tunic, scarf, letter bag
elder        Ansa, a retired reader: a robe to the knee and a long stole striped like lines of writing
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.dont_write_bytecode = True
import bpy
from mathutils import Matrix, Vector

import lorune_head
import movement

SOURCE = open(os.path.join(HERE, "build_character.py"), encoding="utf8").read()
RULE = "# " + "-" * 64 + " "


def section(start, stop):
    a = SOURCE.index(start)
    return compile(SOURCE[a:SOURCE.index(stop, a)], "build_character.py", "exec")


SETUP = compile(SOURCE[:SOURCE.index(RULE + "clothing")], "build_character.py", "exec")
FOLD = section(RULE + "clothing", "stack(COAT, DEEP")
CLOTH = section("stack(COAT, DEEP", "open_layer(.735")
LAYER = section("def open_layer(", "open_layer(.735")
COLLAR = section("loops = []                                                                # soft cream collar", "# affiliation mark")
LIMBS = section(RULE + "arms, hands, legs", RULE + "mesh, armature")
RIG = section(RULE + "mesh, armature", RULE + "animation")

WALK = dict(stride=1.04, cadence=.88, run_stride=.95, run_cadence=.95, bounce=.7, sway=.8, arm_swing=.7, stoop=7, head_pitch=3, lean=1, energy=.75, gesture="precise",
            toe_out=8, finger_curl=12, hem_fix=.6, fingers={f"{n}_{t}": v for t in "LR" for n, v in (("fingers", 1.25), ("fingertips", 1.2), ("thumb", .8))})
PEOPLE = dict(
    resident=dict(tone="dark", size=.985, wide=1.09, deep=1.12, limb=1.05, hem=.70,
                  cloth=dict(sleeve=(.36, .29, .18), body=(.36, .29, .18), cuff=(.105, .150, .052), legs=(.075, .055, .040), extra=(.050, .078, .034), more=(.60, .53, .39)),
                  head=dict(width=.0705, jaw=.66, nose=dict(size=.0145, wide=7.5), mouth=dict(wide=10.3, smile=1.5), brows=dict(thick=1.6), hair=dict(front=52, thick=.009, long=0, bun=.026, bun_el=2)),
                  move=dict(stoop=9, energy=.85, gesture="open", hem_fix=.9)),
    townsperson=dict(tone="light", size=1.02, wide=.97, deep=.98, limb=.98, hem=.66,
                     cloth=dict(sleeve=(.105, .115, .105), body=(.105, .115, .105), cuff=(.42, .25, .10), legs=(.040, .045, .048), extra=(.42, .25, .10), more=(.115, .165, .060)),
                     head=dict(width=.0635, height=.129, jaw=.58, nose=dict(size=.0125, up=22), mouth=dict(wide=9.0, smile=.6), brows=dict(thick=1.0, el=25), hair=dict(front=57, temple=48, thick=.0055, long=.135)),
                     move=dict(stride=1.08, cadence=.95, stoop=3, energy=1.0, gesture="broad", hem_fix=.8)),
    elder=dict(tone="mid", size=.945, wide=1.03, deep=1.07, limb=.95, hem=.40,
               cloth=dict(sleeve=(.60, .53, .39), body=(.60, .53, .39), cuff=(.60, .53, .39), legs=(.105, .100, .085), extra=(.070, .100, .040), more=(.40, .36, .52)),
               head=dict(width=.0665, jaw=.56, nose=dict(size=.0150, wide=6.8, up=18), mouth=dict(wide=9.2, smile=.9), brows=dict(thick=.8, el=22), eyes=dict(open_up=22), hair=dict(front=60, temple=50, thick=.0045, long=0, bun=.016, bun_el=-16)),
               move=dict(stride=.82, cadence=.80, run_stride=.75, run_cadence=.8, bounce=.5, stoop=16, head_pitch=-4, energy=.45, gesture="restrained", hem_fix=.9)))


LAP = [(.40, .166, .096, -.003), (.48, .170, .101, -.003), (.56, .176, .107, -.002), (.64, .180, .112, 0), (.72, .180, .117, .001), (.82, .170, .121, .001)]


def lap_weights(p):
    """A long skirt lies on the thighs all round and turns down over the knees with the shins."""
    pull = smooth(.93, .80, p.z)
    left, low = smooth(-.05, .05, p.x), smooth(.53, .44, p.z)
    w = {f"{b}_{t}": pull * side * part for t, side in (("L", left), ("R", 1 - left)) for b, part in (("thigh", 1 - low), ("shin", low))}
    s_, c = smooth(.96, 1.08, p.z), smooth(1.08, 1.24, p.z)
    w["hips"], w["spine"], w["chest"] = (1 - pull) * (1 - s_), (1 - pull) * s_ * (1 - c), (1 - pull) * s_ * c
    return w


def panel(surface, z0, z1, half, grow, mat, weights, steps=14, across=16, centre=-90, thick=.006):
    """A cloth panel lying on the body: half gives its half angle at each height."""
    loops = []
    for i in range(steps + 1):
        z = lerp(z0, z1, i / steps)
        a = [math.radians(centre + half(z) * (2 * k / across - 1)) for k in range(across + 1)]
        g = grow(z) if callable(grow) else grow
        loops.append([surface(z, q, g) for q in a] + [surface(z, q, g - thick) for q in reversed(a)])
    skin(loops, mat, weights)


def ring(z, half_height, grow, mat, weights, bulge=.003, sides=44):
    """A belt or hem that follows the body all round."""
    rows = [(-1, -.003), (-1, bulge * .4), (-.5, bulge), (.5, bulge), (1, bulge * .4), (1, -.003)]
    skin([[surf(COAT, z + h * half_height, 2 * math.pi * k / sides, grow + g) for k in range(sides)] for h, g in rows], mat, weights, cap=False)


def dress(who):
    on = lambda z, a, g: surf(COAT, z, a, g)
    if who == "resident":
        half = lambda z: 74 - 40 * smooth(1.03, 1.10, z)                        # the bib narrows above the waist
        panel(on, .56, 1.245, half, lambda z: .013 + .006 * smooth(.9, .6, z), EXTRA, skirt_weights, steps=22)
        ring(1.040, .013, .015, EXTRA, skirt_weights)
        panel(on, .895, 1.000, lambda z: 30, .0165, MORE, skirt_weights, steps=6, thick=.005)          # one wide pocket for thread and folders
        for k in range(3):
            p = surf(COAT, 1.000, math.radians(-104 + k * 9), .0145)
            tube(p + Z * -.03, Z, [(0, .0045, .0045), (.055 + .012 * (k % 2), .0045, .0045), (.066 + .012 * (k % 2), .002, .002)], COPPER if k != 1 else CREAM, skirt_weights, wide=X, sides=8, per=1)
        for e in (-1, 1):                                                       # straps over the shoulders to the waist behind
            top = [surf(COAT, z, math.radians(-90 + e * q), .012) for z, q in ((1.235, 28), (1.28, 33), (1.315, 42), (1.335, 62))]
            back = [surf(COAT, z, math.radians(-90 + e * q), .012) for z, q in ((1.336, 90), (1.325, 122), (1.28, 142), (1.18, 154), (1.05, 164))]
            strap(top + back, .013, .0035, EXTRA)
    elif who == "townsperson":
        quilt = lambda z: .016 + .006 * abs(math.sin((z - .80) * math.pi / .052)) ** .6
        open_layer(.80, 1.325, lambda z: 7 + 13 * smooth(1.16, 1.33, z), quilt, EXTRA, MORE, steps=38)
        for h, r, t in ((1.350, .070, .0165), (1.371, .068, .0145)):              # scarf, wound twice
            skin([[Vector(((r + t * math.cos(b)) * math.cos(a), -.036 + (r + t * math.cos(b)) * math.sin(a), h + .006 * math.sin(a * 2 + h * 90) + t * .8 * math.sin(b)))
                   for b in [2 * math.pi * j / 8 for j in range(8)]] for a in [2 * math.pi * k / 28 for k in range(29)]], MORE, ["chest"], cap=False)
        path = [surf(COAT, z, math.radians(a), .026) for z, a in ((1.325, -28), (1.27, -52), (1.18, -76), (1.08, -98), (1.00, -122), (.95, -150), (.93, -180), (.94, 150), (.98, 122), (1.06, 100), (1.16, 78), (1.26, 52), (1.32, 22), (1.340, -4), (1.325, -28))]
        strap(path, .012, .004, COPPER_CLOTH)
        q = surf(COAT, .93, math.radians(140), .060)                            # letter bag behind the right hip, clear of the arm
        n = Vector((q.x, q.y, 0)).normalized()
        m = Matrix.Translation(q) @ Matrix((n.cross(Z), n, Z)).transposed().to_4x4()
        bag(m, (.18, .055, .15))
    else:
        front = [(.60, 27), (.72, 27), (.84, 27), (.96, 27), (1.08, 27), (1.20, 27), (1.28, 30), (1.315, 40), (1.330, 58), (1.333, 85)]
        way = front + [(1.331, 115), (1.326, 148), (1.324, 180), (1.326, 212), (1.331, 245)] + [(z, 360 - q) for z, q in reversed(front)]
        strap([surf(COAT, z, math.radians(-90 + q), .010 + .006 * smooth(.9, .6, z)) for z, q in way], .025, .004, EXTRA,
              [face_of(z, math.radians(-90 + q)) for z, q in way])                # the stole: one length, round the neck and down in front
        for e in (-1, 1):
            for k in range(9):                                                  # each stripe is a line of writing, no two the same length
                z = .635 + k * .026
                w = 8.6 - 1.5 * ((k * 5 + (e > 0) * 2) % 4)
                panel(on, z, z + .008, lambda z, w=w: w, .0225, MORE, skirt_weights, steps=1, across=4, centre=-90 + e * 27 - (8.6 - w), thick=.005)
        ring(1.030, .010, .006, MORE, skirt_weights)


def face_of(z, a):
    """Outward direction of the coat at a height and angle."""
    up, round_ = surf(COAT, z + .006, a, 0) - surf(COAT, z - .006, a, 0), surf(COAT, z, a + .04, 0) - surf(COAT, z, a - .04, 0)
    return round_.cross(up).normalized()


def strap(path, half, thick, mat, faces=None):
    """A flat band through points on the body, its face turned outward."""
    pts = catmull([list(p) for p in path], 5)
    pts = [Vector(p) for p in pts]
    turn = [Vector(n) for n in catmull([list(n) for n in faces], 5)] if faces else None
    loops = []
    for i, p in enumerate(pts):
        along = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        out = Vector((p.x, p.y + .02, 0)).normalized() * (1 - .8 * smooth(1.30, 1.34, p.z)) + Z * smooth(1.30, 1.34, p.z)
        out = turn[i] if turn else out
        side = along.cross(out).normalized()
        out = side.cross(along).normalized()
        loops.append([p + side * half + out * 0, p + side * half * .9 + out * thick, p - side * half * .9 + out * thick, p - side * half, p - side * half * .9 - out * thick, p + side * half * .9 - out * thick])
    skin(loops, mat, skirt_weights)


def bag(m, size):
    hold = lambda p: {"hips": 1.0}
    w, d, h = size
    for lo, hi, grow, mat in ((-h / 2, h / 2, 0, COPPER_CLOTH), (h * .02, h / 2 + .006, .006, EXTRA)):
        rows = []
        for z, k in ((lo, .90), (lo + .008, 1), (hi - .008, 1), (hi, .90)):
            r = []
            for j in range(20):
                a = 2 * math.pi * j / 20
                c, s_ = math.cos(a), math.sin(a)
                r.append(m @ Vector(((w / 2 + grow) * k * math.copysign(abs(c) ** .35, c), (d / 2 + grow) * k * math.copysign(abs(s_) ** .35, s_), z)))
            rows.append(r)
        skin(rows, mat, hold)
    p = m @ Vector((0, d / 2 + .008, h * .05))
    blob(p, (.011, .011, .011), COPPER, hold)


for WHO, ONE in PEOPLE.items():
    exec(SETUP)
    EXTRA, MORE = len(MATS), len(MATS) + 1
    COPPER_CLOTH = DARK
    c = ONE["cloth"]
    for i, name, col in ((1, "Sleeve cloth", c["sleeve"]), (2, "Body cloth", c["body"]), (3, "Cuffs and soles", c["cuff"]), (4, "Trousers", c["legs"])):
        MATS[i].name = name
        MATS[i].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*col, 1)
    MATS += [material("Second layer", c["extra"]), material("Third layer", c["more"])]
    if WHO != "townsperson":                                                      # long skirts hang close to the legs, so they lie on them when seated
        COAT = [(z, rx, ry / ONE["deep"], yc) for z, rx, ry, yc in LAP if z >= ONE["hem"]] + [r for r in COAT if r[0] > .83]
    COAT = [(z, rx * (1 + (ONE["wide"] - 1) * smooth(1.33, 1.20, z)), ry * (1 + (ONE["deep"] - 1) * smooth(1.33, 1.20, z)), yc) for z, rx, ry, yc in COAT]
    low = COAT[0]
    if ONE["hem"] < low[0]:
        COAT = [(ONE["hem"], low[1] * 1.03, low[2] * 1.05, low[3] + .004)] + COAT
    elif ONE["hem"] > low[0]:
        COAT = [r for r in COAT if r[0] > ONE["hem"] + .02]
        COAT = [(ONE["hem"], COAT[0][1] * 1.02, COAT[0][2] * 1.02, COAT[0][3])] + COAT
    exec(FOLD)
    if WHO == "townsperson":
        exec(CLOTH)
    else:                                                                         # a long skirt, open at the hem with cloth inside
        skirt_weights, hem = lap_weights, ONE["hem"]
        inside = [[surf(COAT, hem + h, 2 * math.pi * k / 40, -.007) for k in range(40)] for h in (.18, .12, .06, .02, .002)]
        outside = [[Vector((rx * math.cos(2 * math.pi * k / 40), yc + ry * math.sin(2 * math.pi * k / 40), z)) for k in range(40)] for z, rx, ry, yc in catmull(COAT, 3)]
        skin(inside + outside, DEEP, skirt_weights)
        exec(LAYER)
    exec(COLLAR)
    dress(WHO)
    exec(LIMBS)
    exec(RIG)
    face, tone = lorune_head.fit(arm, ONE["tone"], ONE["head"])
    lorune_head.skin_color(MATS, tone)
    grips = [bpy.data.objects["Hand_L"], bpy.data.objects["Hand_R"]]
    if ONE["size"] != 1:                                                          # taller or shorter as a whole, scale already applied
        s = ONE["size"]
        arm.scale = (s, s, s)
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action="DESELECT")
        for o in (arm, body, face):
            o.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        for o in (body, face):
            if abs(o.scale.x - 1) > 1e-5 or max((o.matrix_world @ v.co).z for v in face.data.vertices) > 1.9:
                print("PROBLEM scale", o.name, o.scale)
    path = os.path.join(HERE, "civilians", f"lorune_{WHO}.glb")
    lorune_head.export(path, (arm, body, face, *grips))
    used = {MATS[q.material_index].name for q in body.data.polygons}
    print("CIVILIAN", WHO, "triangles", lorune_head.triangles(body, face), "materials", len(used) + 1, "height %.3f" % max((face.matrix_world @ v.co).z for v in face.data.vertices))
    movement.build(path, path, WALK | ONE["move"])
print("BUILD OK")
