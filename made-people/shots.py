"""The pictures, one function each. See render.py."""
from render import *

SHOTS = {}


def shot(f):
    SHOTS[f.__name__.lstrip("_")] = f
    return f


@shot
def raw_tender():
    fresh(), studio()
    load("raw/tender_crew.glb", (-.75, 0, 0))
    load("raw/tender_eva.glb", (.75, 0, 0), 180)
    shoot("raw_tender", (0, -5.2, 1.5), (0, 0, .86), 62, (1600, 1200))
    shoot("raw_tender_face", (-.40, -1.6, 1.55), (-.75, 0, 1.42), 62, (1200, 1000))


CLIPS = [("Idle", .4), ("Walk", .25), ("Run", .25), ("Sit", 9), ("Console", 1.0), ("Talk", 1.6), ("Aim", .5), ("Fall", 9), ("Greeting", 1.4), ("Hit", .4)]


def sheet(name, clips, views=((2.4, -4.4, 1.3),)):
    """Test only: many clips of one body in one picture, four across."""
    fresh(), studio(2.6)
    for i, (c, t) in enumerate(clips):
        info = 9 if t == 9 else t
        load(name + ".glb", ((i % 5 - 2) * 1.35, (i // 5) * 1.9 - .5, 0), 28, c, min(info, LAST.get(c, 99)))
    shoot("t_" + name, (0, -10.5, 3.6), (0, .35, .75), 62, (2000, 1240))


LAST = {"Sit": 1.55, "Fall": 1.4}


@shot
def t_tender():
    sheet("tender_crew", CLIPS)


@shot
def t_tender_eva():
    sheet("tender_eva", [("EVA_Float", 1), ("EVA_Walk", .2), ("EVA_Walk", .9), ("EVA_Reach", 1.3), ("Seated", 1), ("Walk", .3), ("Face_Glad", .5), ("Face_Worried", .5), ("Blink", .2), ("Aim", .5)])


@shot
def t_faces():
    fresh(), studio(1.6)
    for i, (c, t) in enumerate([("Idle", 0), ("Voice_Open", .5), ("Voice_Talk", .6), ("Face_Glad", .5), ("Face_Worried", .5), ("Blink", .2)]):
        load("tender_crew.glb", ((i % 3 - 1) * .55, 0, -(i // 3) * .45), 0, c, t)
        if i < 3:
            for o in bpy.data.objects:
                if o.type == "MESH" and o.name.startswith("Tender") and not o.get("cut"):
                    o["cut"] = 1
    shoot("t_faces", (0, -4.2, 1.35), (0, 0, 1.30), 85, (1800, 1000))


SMALL = [("Idle", .8), ("Move", .2), ("Turn_L", .3), ("Work", 1), ("Work", 3.7), ("Greet", .9), ("Greet", 1.4), ("Alert", .9), ("Rest", 1), (None, 0)]


@shot
def t_small():
    fresh(), studio(1.6)
    for i, (c, t) in enumerate(SMALL):
        load("tender_small.glb", ((i % 5 - 2) * .72, (i // 5) * 1.0 - .4, 0), (38, 38, 38, 62, 38)[i % 5], c, t)
    shoot("t_small", (0, -5.2, 1.9), (0, .1, .28), 72, (2000, 1240))


def alcove(x=0, y=0, turn=0, clips=()):
    """Several mechanisms can be open at once: each clip is held on the parts it moves."""
    hub, new = load("alcove.glb", (x, y, 0), turn)
    for o in new:
        if o.animation_data:
            for c in clips:
                hold(o, c, 9)
    return hub, new


@shot
def t_alcove():
    fresh(), studio(1.6)
    alcove(-1.7)
    alcove(0, clips=("Seat_Fold", "Drawer_01_Open", "ServiceArm_Extend"))
    load("tender_crew.glb", (-.295, .096, .012), 0, "Docked", 1)
    load("tender_small.glb", (.300, -.035, .007), 0, "Rest", 1)
    alcove(1.7)
    load("tender_crew.glb", (1.405, .096, .012), 0, "Docked", 1)
    load(PROJECT + "/common-resolve/crew/officer_plum.glb", (2.0, -.255, 0), 0, "Sit", 9)
    shoot("t_alcove", (-1.0, -6.0, 1.6), (0, 0, 1.05), 50, (2400, 1300))
    shoot("t_alcove_side", (-1.3, -2.2, 1.9), (0, 0, 1.0), 40, (1800, 1500))


@shot
def t_tools():
    fresh(), studio(.5)
    load("fitall.glb", (-.13, 0, .11), 55)
    load("seam_light.glb", (.13, 0, .11), 55)
    load("fitall.glb", (-.13, .3, .11), -125, "Head_Change", .3)
    load("seam_light.glb", (.13, .3, .11), -125, "Shade_Open", 9)
    shoot("t_tools", (0, -.9, .42), (0, .1, .11), 62, (1800, 1100))


def give(new, tool, side="R"):
    """Puts a tool in a hand: its origin and axes go straight onto the Hand node."""
    hand = next(o for o in new if o.name.startswith("Hand_" + side))
    bpy.context.view_layer.update()
    hub, _ = load(tool)
    hub.matrix_world = Matrix.Translation(hand.matrix_world.translation) @ hand.matrix_world.to_quaternion().to_matrix().to_4x4()
    return hub


def hands(body, clips, tool=None):
    """Test only: both hands close up in every clip."""
    fresh(), studio()
    for i, (c, t) in enumerate(clips):
        hub, new = load(body + ".glb", (0, 0, 0), 0, c, t)
        extra = give(new, tool) if tool and c in ("Aim", "Work", "EVA_Work") else None
        rig = rig_of(new)
        for sd, off in (("R", Vector((-.30, -.42, .16))), ("L", Vector((.30, -.42, .16)))):
            p = rig.matrix_world @ rig.pose.bones["fingers_" + sd].head
            shoot(f"h_{body}_{i:02d}_{c}_{sd}", p + off, p, 45, (560, 560))
        for o in list(bpy.data.objects):
            if o == hub or o in new or o == extra or (extra and o.parent == extra) or (o.parent and o.parent.parent == extra and extra):
                bpy.data.objects.remove(o)


ALL = [("Idle", .5), ("Walk", .1), ("Walk", .55), ("Run", .2), ("Turn_L", .4), ("Sit", 9), ("Console", 1), ("Console", 2.4), ("Talk", 1), ("Talk", 2.6), ("Aim", .5), ("Hit", .4), ("Fall", 9),
       ("Greeting", 1.4), ("Seated", 2), ("Docked", 1), ("Work", 1)]


@shot
def h_tender():
    hands("tender_crew", ALL, "fitall.glb")


@shot
def t_work():
    fresh(), studio(1.2)
    _, new = load("tender_crew.glb", (-.7, 0, 0), 40, "Work", 1)
    give(new, "fitall.glb")
    _, new = load("tender_crew.glb", (.7, 0, 0), -50, "Work", 3.4)
    give(new, "fitall.glb")
    _, new = load("tender_crew.glb", (1.9, 0, 0), 40, "Aim", 1)
    give(new, "fitall.glb")
    load("tender_crew.glb", (-1.9, 0, 0), 30, "Voice_Open", .5)
    shoot("t_work", (0, -5.6, 1.5), (0, 0, .7), 50, (2000, 1000))


# ================================================================ finished pictures
def person(prefix, file, height, clips=("Idle", "Greeting"), face=1.5, times=(.5, 1.4), wide=1.0, reach=1.02):
    """Front, back, face and greeting, whole body, for one character."""
    far = height * 2.10 * wide
    mid = height * .5
    for name, clip, t, turn in ((prefix + "_front", clips[0], times[0], 14), (prefix + "_back", clips[0], times[0], 200), (prefix + "_greeting", clips[1], times[1], 8)):
        fresh(), studio(max(height / 1.7, .55))
        load(file, (0, 0, 0), turn, clip, t)
        shoot(name, (0, -far * 1.12, mid * 1.35), (0, 0, mid * .985), 68)
    fresh(), studio(max(height / 1.7, .55))
    load(file, (0, 0, 0), 16, clips[0], times[0])
    shoot(prefix + "_face", (0, -reach, face + .02), (0, 0, face), 62)


@shot
def tender():
    person("tender", "tender_crew.glb", 1.665, face=1.46)


@shot
def small():
    person("tender_small", "tender_small.glb", .64, ("Idle", "Greet"), .50, (.8, .95), 1.14, .78)


@shot
def eva():
    for name, turn, clip, t in (("tender_eva_front", 14, "Idle", .5), ("tender_eva_back", 205, "Idle", .5)):
        fresh(), studio()
        load("tender_eva.glb", (0, 0, 0), turn, clip, t)
        shoot(name, (0, -4.05, 1.13), (0, .02, .82), 64)


def stars():
    """Dark blue-black sky with small stars, and hard warm sunlight from the upper left."""
    s = bpy.context.scene
    w = bpy.data.worlds.new("Space")
    s.world = w
    w.use_nodes = True
    n, l = w.node_tree.nodes, w.node_tree.links
    v = n.new("ShaderNodeTexVoronoi")
    v.inputs["Scale"].default_value = 170
    r = n.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].position, r.color_ramp.elements[0].color = .0, (1, 1, 1, 1)
    r.color_ramp.elements[1].position, r.color_ramp.elements[1].color = .075, (0, 0, 0, 1)
    c = n.new("ShaderNodeTexCoord")
    add = n.new("ShaderNodeMixRGB")
    add.blend_type, add.inputs[0].default_value, add.inputs[2].default_value = "ADD", 1, (.004, .007, .016, 1)
    l.new(c.outputs["Generated"], v.inputs["Vector"]), l.new(v.outputs["Distance"], r.inputs[0]), l.new(r.outputs[0], add.inputs[1]), l.new(add.outputs[0], n["Background"].inputs[0])
    for name, e, rot, col in (("Sun", 4.2, (math.radians(48), 0, math.radians(38)), (1, .93, .84)), ("Rim", 1.3, (math.radians(70), 0, math.radians(200)), (.6, .75, 1)), ("Fill", .5, (math.radians(20), 0, math.radians(-60)), (.6, .7, 1))):
        d = bpy.data.lights.new(name, "SUN")
        d.energy, d.color, d.angle = e, col, .02
        o = bpy.data.objects.new(name, d)
        o.rotation_euler = rot
        s.collection.objects.link(o)


def on_hull(x, y, top=60):
    s = bpy.context.scene
    ok, p, n, _, ob, _ = s.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector((x, y, top)), Vector((0, 0, -1)))
    print("HULL", ok, [round(v, 2) for v in p], [round(v, 2) for v in n], ob.name if ob else None, flush=True)
    return p, n


@shot
def hull_work():
    s = fresh()
    stars()
    _, ship = load(PROJECT + "/common-resolve/common_resolve.glb")
    lock = next(o for o in ship if o.name == "Airlock_01").matrix_world.translation.copy()
    bpy.context.view_layer.update()
    for k, (x, y, way, cw) in enumerate(SPOTS):
        if not FINAL or k == BEST:
            p, n = on_hull(x, y)
            hub, new = load("tender_eva.glb", (0, 0, 0), 0, "EVA_Work", 3.45)
            back = -(Vector(way) - n * Vector(way).dot(n)).normalized()
            hub.rotation_mode = "QUATERNION"
            hub.location, hub.rotation_quaternion = p, Matrix((back.cross(n), back, n)).transposed().to_quaternion()
            bpy.context.view_layer.update()
            give(new, "fitall.glb")
            side = back.cross(n)
            bpy.context.view_layer.update()
            tip = next(o for o in bpy.data.objects if o.name.startswith("Tip")).matrix_world.translation     # an open service point to work on
            e = tip - n * (tip - p).dot(n)
            for k2, (r, h, m2) in enumerate(((.115, .010, mat("Hatch rim", (.36, .20, .09), .9, .35)), (.095, .014, mat("Hatch well", (.03, .035, .045), .3, .5)), (.012, .020, mat("Bolt", (.5, .5, .52), .9, .3)))):
                bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=h * 2, location=e, rotation=n.to_track_quat("Z", "Y").to_euler())
                bpy.context.object.data.materials.append(m2)
            fill = area(p - back * 4 + side * 3 * cw + n * 3, 160, 3, (.8, .88, 1), p + n * .7)
            cam = p - back * 2.6 + side * 1.5 * cw + n * 1.25
            shoot("72_tender_on_the_hull" + ("" if FINAL else f"_{k}"), cam, p + n * .62 + side * .3 * cw, 30, (1600, 900), n)


SPOTS = [(38.62, -21.75, (1, -.75, 0), -1), (38.9, -20.9, (1, -.75, 0), -1), (38.75, -23.0, (1, -.75, 0), -1)]
BEST = 2


@shot
def lineup():
    """A human officer, then the made peoples: the small Tender, the tall one, a Likewise in crew clothes and one in her own."""
    fresh(), studio(1.6)
    load(PROJECT + "/common-resolve/crew/officer_plum.glb", (-1.62, 0, 0), 12, "Idle", .5)
    load("tender_crew.glb", (-.76, 0, 0), 8, "Idle", .5)
    load("tender_small.glb", (-.10, -.15, 0), -4, "Idle", .8)
    load("likewise_crew.glb", (.60, 0, 0), -6, "Idle", .5)
    load("likewise_civilian.glb", (1.50, 0, 0), -12, "Idle", .5)
    shoot("70_lineup", (-.04, -7.0, 1.40), (-.04, 0, .90), 61, (1600, 900))


def cube(size, at, m, bevel=.01):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    v = o.modifiers.new("Bevel", "BEVEL")
    v.width, v.segments = bevel, 3
    o.data.materials.append(m)
    return o


@shot
def alcove_use():
    """A plain corridor built only for this picture, with the alcove set into its wall."""
    s = fresh()
    w = bpy.data.worlds.new("Corridor")
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.10, .11, .125, 1)
    wall, trim, floor, lamp = mat("Wall", (.40, .41, .43), .2, .5), mat("Trim", (.030, .075, .17), .2, .5), mat("Deck", (.10, .11, .13), .1, .6), mat("Strip", (1, .80, .58), 0, .5, 2.5)
    cube((12, 4, .1), (0, -1.2, -.05), floor)
    cube((12, .1, .1), (0, .40, 2.62), trim)
    for x in (-4.02, -2.65, -1.28, 0, 1.28, 2.65, 4.02):
        if x == 0:
            cube((1.24, .16, .50), (0, .37, 2.42), wall, .02)
        elif abs(x) > 1:
            cube((1.34, .16, 2.52), (x + (.0 if x > 0 else -.0), .37, 1.41), wall, .03)
            cube((1.34, .18, .13), (x, .37, .075), trim, .01)
            cube((1.10, .02, .045), (x, .285, 2.36), lamp, .004)
            cube((1.10, .06, .035), (x, .27, 1.02), mat("Rail", (.36, .20, .09), .9, .35), .012)
    for x in (-1.0, 1.0):
        cube((.75, .16, 2.52), (x * .985, .372, 1.41), wall, .02) if False else None
    _, al = alcove(0, clips=("Drawer_01_Open",))
    load("tender_crew.glb", (-.295, .096, .012), 0, "Docked", 1)
    load("likewise_crew.glb", next(o for o in al if o.name.startswith("Seat_01")).matrix_world.translation, 0, "Seated", 1.6)
    load("tender_small.glb", (1.30, -.62, 0), -52, "Idle", .8)
    area((-1.8, -3.0, 2.5), 90, 1.4, (1, .92, .82), (0, 0, 1))
    area((2.2, -2.2, 2.3), 45, 1.6, (.8, .9, 1), (0, 0, .9))
    shoot("71_alcove", (-1.15, -4.6, 1.45), (.12, .1, 1.03), 36, (1600, 900))


@shot
def small_work():
    """On the bridge of the Common Resolve, tightening something under a console while the officer above it works on."""
    s = fresh()
    w = bpy.data.worlds.new("Bridge")
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.05, .06, .085, 1)
    load(PROJECT + "/common-resolve/common_resolve_bridge.glb")
    area((-.6, -2.4, 2.7), 90, 2.4, (1, .92, .82), (-1.4, -3.6, .3))
    area((.2, -5.4, 1.7), 45, 1.4, (.8, .9, 1), (-1.3, -3.6, .4))
    area((-3.6, -1.6, 2.6), 60, 2.0, (.85, .92, 1), (-2.4, -3.4, .8))
    bpy.context.view_layer.update()
    for y in (-3.75, -3.85, -3.95, -4.05, -4.15, -4.25):      # find the end panel of the helm console
        ok, p, n, _, ob, _ = s.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector((-.7, y, .235)), Vector((-1, 0, 0)))
        print("HULL", y, ok, [round(v, 2) for v in p], [round(v, 2) for v in n], ob.name if ob else None)
        if ok and p.x > -2.0 and n.x > .5:
            break
    d = -Vector((n.x, n.y, 0)).normalized()
    q = p - d * .435
    load("tender_small.glb", (q.x, q.y, 0), math.degrees(math.atan2(d.x, -d.y)), "Work", 3.62)
    out = Vector((-d.y, d.x, 0))
    shoot("73_small_tender_at_work", Vector((q.x, q.y, .66)) + out * 1.62 - d * .12, Vector((q.x, q.y, .37)) + d * .10, 33, (1600, 900))


@shot
def tools():
    fresh(), studio(.5)
    for name, at, high, turn in (("fitall.glb", (-.105, .0), .031, 35), ("seam_light.glb", (.120, .005), .0165, 20)):
        hub, _ = load(name)
        hub.rotation_euler = (0, math.radians(90), math.radians(turn))
        hub.location = (*at, high)
    shoot("19_equipment", (.055, -.74, .62), (.055, .0, .0), 58, (1600, 900))


@shot
def held():
    fresh(), studio()
    _, new = load("tender_crew.glb", (0, 0, 0), 42, "Aim", .5)
    give(new, "fitall.glb")
    shoot("20_equipment_held", (0, -4.05, 1.13), (0, 0, .82), 64)


@shot
def t_eva():
    fresh(), studio(2)
    for i, (c, t) in enumerate((("EVA_Float", 1), ("EVA_Walk", .1), ("EVA_Walk", .5), ("EVA_Walk", .9), ("EVA_Reach", 1.2))):
        load("tender_eva.glb", ((i - 2) * 1.2, 0, 0), 60, c, t)
    shoot("t_eva", (0, -9, 1.6), (0, 0, .8), 66, (2000, 800))


@shot
def likewise():
    person("likewise_crew", "likewise_crew.glb", 1.806, face=1.645, times=(.5, 1.75))


@shot
def civilian():
    person("likewise_civilian", "likewise_civilian.glb", 1.755, face=1.595, times=(.5, 1.75))


@shot
def cover():
    for name, turn, clip in (("likewise_eva_front", 14, "Idle"), ("likewise_eva_back", 205, "Idle")):
        fresh(), studio()
        load("likewise_eva.glb", (0, 0, 0), turn, clip, .5)
        shoot(name, (0, -4.40, 1.24), (0, .02, .92), 64)


@shot
def t_cover():
    fresh(), studio(2)
    for i, (c, t) in enumerate((("EVA_Float", 1), ("EVA_Walk", .1), ("EVA_Walk", .5), ("EVA_Walk", .9), ("EVA_Reach", 1.2))):
        load("likewise_eva.glb", ((i - 2) * 1.2, 0, 0), 60, c, t)
    shoot("t_cover", (0, -9, 1.7), (0, 0, .9), 66, (2000, 900))
    fresh(), studio()
    for i, (t, turn) in enumerate(((.4, 30), (9, 30), (9, 90))):
        load("likewise_eva.glb", ((i - 1) * .55, 0, 0), turn, "Visor_Close", t)
    shoot("t_visor", (0, -2.6, 1.75), (0, 0, 1.62), 62, (1800, 800))


@shot
def t_inside():
    """How deep each seated Likewise sinks into the alcove, by material."""
    from mathutils.bvhtree import BVHTree
    for f in ("likewise_crew.glb", "likewise_civilian.glb"):
        fresh()
        _, al = alcove(0)
        seat = next(o for o in al if o.name.startswith("Seat_01")).matrix_world.translation.copy()
        _, new = load(f, seat, 0, "Seated", .5)
        dg = bpy.context.evaluated_depsgraph_get()
        vs, fs = [], []
        for o in al:
            if o.type == "MESH" and not o.hide_render:
                b = len(vs)
                vs += [o.matrix_world @ v.co for v in o.data.vertices]
                fs += [tuple(i + b for i in p.vertices) for p in o.data.polygons]
        tree = BVHTree.FromPolygons(vs, fs)
        for o in new:
            if o.type == "MESH" and not o.hide_render:
                e = o.evaluated_get(dg)
                me = e.to_mesh()
                worst = {}
                for p in me.polygons:
                    c = o.matrix_world @ p.center
                    loc, n, _, dist = tree.find_nearest(c)
                    if (c - loc).dot(n) < 0 and dist < .12:
                        k = me.materials[p.material_index].name
                        worst[k] = max(worst.get(k, (0,)), (round(dist, 3), [round(x, 2) for x in c]))
                print("CHECK", f, o.name, worst)


@shot
def t_grip():
    """The Seam Light in the hand of each Likewise, and the seat of the alcove from the side."""
    fresh(), studio()
    for i, f in enumerate(("likewise_crew.glb", "likewise_civilian.glb", "likewise_eva.glb")):
        _, new = load(f, ((i - 1) * 1.1, 0, 0), 0, "Aim", .5)
        give(new, "seam_light.glb")
        rig = rig_of(new)
        rig.pose.bones["upper_arm_L"].scale = (.001,) * 3                       # the other hand out of the way
        p = rig.matrix_world @ rig.pose.bones["fingers_R"].head
        for k, off in enumerate((Vector((-.32, -.10, .06)), Vector((.32, .02, .06)), Vector((.05, -.34, .05)), Vector((.06, .10, .32)))):
            shoot(f"t_grip_{i}{k}", p + off, p, 42, (900, 900))


@shot
def t_seat():
    for i, f in enumerate(("likewise_crew.glb", "likewise_civilian.glb")):
        fresh(), studio()
        _, al = alcove(0)
        seat = next(o for o in al if o.name.startswith("Seat_01")).matrix_world.translation
        load(f, seat, 0, "Seated", .5)
        for k, (at, to) in enumerate((((2.6, -1.6, 1.0), (.3, -.25, .65)), ((.5, -2.6, 1.3), (.3, -.1, .85)), ((1.35, -.10, 1.30), (.3, .05, 1.18)), ((.3, -.35, 2.0), (.3, .10, 1.15)))):
            shoot(f"t_seat_{i}{k}", at, to, 50, (1000, 1000))


@shot
def greetings():
    for n, h in (("crew", 1.806), ("civilian", 1.755)):
        fresh(), studio(h / 1.7)
        load(f"likewise_{n}.glb", (0, 0, 0), 8, "Greeting", 1.75)
        shoot(f"likewise_{n}_greeting", (0, -h * 2.352, h * .675), (0, 0, h * .4925), 68)


@shot
def t_greeting():
    fresh(), studio(1.4)
    for i, (n, t, turn) in enumerate((("crew", .5, 0), ("crew", 1.75, 0), ("crew", 1.75, 60), ("civilian", 1.75, -35), ("eva", 1.75, 0))):
        load(f"likewise_{n}.glb", ((i - 2) * .85, 0, 0), turn, "Greeting", t)
    shoot("t_greeting", (0, -6, 1.5), (0, 0, .95), 50, (2400, 1200))


@shot
def t_feet():
    fresh(), studio()
    for i, (f, c, t) in enumerate((("crew", "Idle", 0), ("crew", "Walk", .1), ("crew", "Walk", .5), ("civilian", "Idle", 0), ("civilian", "Walk", .1), ("eva", "Idle", 0), ("eva", "Walk", .1))):
        load(f"likewise_{f}.glb", ((i - 3) * .55, 0, 0), 215, c, t)
    shoot("t_feet", (0, -3.6, .5), (0, 0, .16), 42, (2600, 700))


@shot
def t_hem():
    for f in ("likewise_crew", "likewise_civilian"):
        fresh(), studio(1.6)
        for i, (c, t) in enumerate((("Walk", .1), ("Walk", .35), ("Run", .2), ("Run", .45), ("Aim", .5))):
            load(f + ".glb", ((i - 2) * .8, 0, 0), 25, c, t)
        shoot("t_hem_" + f, (0, -5.2, 1.0), (0, 0, .85), 50, (2400, 900))


BODY = [("Idle", .5), ("Walk", .1), ("Walk", .55), ("Run", .2), ("Turn_L", .4), ("Turn_R", .4), ("Sit", 9), ("Stand_Up", .6), ("Console", 1), ("Console", 2.4), ("Talk", 1), ("Talk", 2.6), ("Aim", .5), ("Hit", .4), ("Fall", 9), ("Greeting", 1.4), ("Seated", 2)]


@shot
def h_crew():
    hands("likewise_crew", BODY, "seam_light.glb")


@shot
def h_civilian():
    hands("likewise_civilian", BODY)


@shot
def h_cover():
    hands("likewise_eva", BODY[1:3] + BODY[6:13] + [("Greeting", 1.4), ("EVA_Float", 1), ("EVA_Walk", .5), ("EVA_Reach", 1.2)], "seam_light.glb")


@shot
def t_back():
    """How far back each seated Likewise reaches, by height, from the seat marker."""
    for f in ("likewise_crew.glb", "likewise_civilian.glb"):
        fresh()
        _, new = load(f, (0, 0, 0), 0, "Seated", .5)
        dg = bpy.context.evaluated_depsgraph_get()
        pts = [o.matrix_world @ v.co for o in new if o.type == "MESH" and not o.hide_render for v in o.evaluated_get(dg).to_mesh().vertices]
        print("CHECK", f, {round(z, 2): round(max((p.y for p in pts if abs(p.x) < .17 and z <= p.z < z + .06), default=0), 3) for z in (.40 + .06 * i for i in range(17))})
