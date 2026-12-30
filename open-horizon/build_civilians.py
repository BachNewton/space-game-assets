"""Builds three Marowen who don't serve: a gardener who lives aboard, a boatwright from Longquay, and an elder.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_civilians.py [-- options, see kit.py]

Writes civilians/marowen_resident, _townsperson and _elder .glb with the shared movement clips, and renders 60 and 61.
They share the crew's skeleton and hands (marowen.py) and wear their own clothes.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from marowen import *  # noqa: F403
from marowen_faces import beads, express, give_head, write_tones

SKIN, TUNIC, OVER, TROUSER, SHOE, TRIM = range(6)
ALL = ["hips", "spine", "chest", "thigh_L", "thigh_R"]
UPPER_BODY = ["hips", "spine", "chest"]


def build_of(waist=1.0, chest=1.0, hem=None):
    """The shared torso with another build. hem: extra rows below the hip, as (z, half width, half depth, y centre)."""
    k = curve([(.7, waist), (1.10, waist), (1.24, chest), (1.36, 1), (1.45, 1)])
    return [*(hem or []), *[(z, a * k(z), b * k(z), c) for z, a, b, c in TORSO if not hem or z > hem[-1][0] + .03]]


def garment(b, rows, z0, z1, n, grow, thick, half_gap, mat, bones, sides=48):
    """A layer worn over the torso, open at the front by half_gap degrees each side (a function of height)."""
    loops = []
    for i in range(n + 1):
        z = z0 + (z1 - z0) * i / n
        g = half_gap(z)
        a = [rad(-90 + g + (360 - 2 * g) * k / sides) for k in range(sides + 1)]
        edge = lambda k: thick * min(1, 6 * min(k, sides - k) / sides + .35)
        loops.append([surf(rows, z, q, grow + edge(k)) for k, q in enumerate(a)] + [surf(rows, z, q, grow - .003) for q in reversed(a)])
    b.skin(loops, mat, bones)


def panel(b, rows, z0, z1, n, a0, a1, m, grow, thick, mat, bones):
    """A flat piece lying on the torso between two angles; each may be a function of height."""
    f = lambda v, z: v(z) if callable(v) else v
    loops = []
    for i in range(n + 1):
        z = z0 + (z1 - z0) * i / n
        a = [rad(f(a0, z) + (f(a1, z) - f(a0, z)) * k / m) for k in range(m + 1)]
        loops.append([surf(rows, z, q, grow + thick) for q in a] + [surf(rows, z, q, grow - .003) for q in reversed(a)])
    b.skin(loops, mat, bones)


def collar(b, mat, high=.030, fat=.010, bones=("chest", "neck")):
    """Soft collar that meets the neck all round."""
    prof = [(0, .000), (.0, fat), (.45, fat * 1.15), (.85, fat * .9), (1, .002), (.7, -.004), (.2, -.004)]
    b.skin([[Vector(((.0625 + g) * math.cos(a), .0175 + (.0625 + g) * math.sin(a), 1.420 + h * (high + .008 * math.sin(a))))
             for a in [2 * math.pi * k / 40 for k in range(40)]] for h, g in prof], mat, list(bones), cap=False)


def limbs(b, cloth, sleeve, arm=1.0, leg=1.0, cuff=None, wide=0.0, shoe=0.0):
    """Arms with a sleeve down to `sleeve` metres along the arm, hands, trousers and low shoes. shoe: how high they reach."""
    for tag, sx in (("L", 1), ("R", -1)):
        o, d = Vector((sx * SHOULDER.x, SHOULDER.y, SHOULDER.z)), Vector((sx * ARM_DIR.x, 0, ARM_DIR.z))
        bones = [f"shoulder_{tag}", f"upper_arm_{tag}", f"forearm_{tag}"]
        r = curve([(-.06, .025), (-.034, .049), (0, .061), (.05, .0625), (.14, .059), (.23, .0555), (.33, .053), (.43, .047), (.52, .042)])
        ts = [-.06, -.034, 0, .05, .14, .23] + [t for t in (.275, .33, .43) if t < sleeve - .03] + [sleeve]
        b.tube(o, d, [(t, r(t) * arm + wide * max(t - .3, 0), r(t) * arm * .95 + wide * max(t - .3, 0)) for t in ts], cloth, bones)
        if sleeve < .5:                                              # bare forearm below a rolled sleeve
            skin_r = curve([(.2, .043), (.30, .0425), (.40, .037), (.52, .0275)])
            b.tube(o, d, [(t, skin_r(t) * arm, skin_r(t) * arm * .93) for t in (.24, .30, .36, .42, .48, .53)], SKIN, bones[1:])
        w = r(sleeve) * arm + wide * max(sleeve - .3, 0)
        a, e = cuff or (.030, .004)
        b.tube(o, d, [(sleeve - a, w - .006, w - .008), (sleeve - a + .003, w + e, w + e - .002), (sleeve - .002, w + e, w + e - .002), (sleeve + .001, w - .010, w - .012)],
               TRIM, bones[1:], per=1)
        hand(b, tag, SKIN)
        x = sx * .114
        b.stack([(.085, .050 * leg, .056 * leg, .012), (.10, .057 * leg, .063 * leg, .012), (.26, .062 * leg, .070 * leg, .009), (.38, .067 * leg, .073 * leg, .005),
                 (.485, .070 * leg, .075 * leg, -.001), (.63, .080 * leg, .087 * leg, 0), (.77, .088, .098, .002), (.90, .072, .092, .002)],
                TROUSER, [f"thigh_{tag}", f"shin_{tag}"], x=x, sides=24)
        top = .098 + shoe
        b.stack([(0, .051, .128, -.044), (.012, .055, .133, -.044), (.032, .055, .131, -.043), (.058, .052, .112, -.031), (.082, .049, .083, -.009),
                 (.098, .050, .066, .008), (top, .053 if shoe else .046, .060, .012)], SHOE, [f"foot_{tag}", f"shin_{tag}"] if shoe else [f"foot_{tag}"], x=sx * .120, sides=28)


def resident(b):
    """Grows food under the ribs and cooks it: rolled sleeves, a long linen apron with a deep pocket, soft shoes."""
    rows = build_of(.93, .95, [(.700, .222, .166, .004), (.76, .216, .162, .004), (.86, .208, .154, .003)])
    b.stack(rows, TUNIC, ALL, sides=44, per=4)
    collar(b, TUNIC, .018, .012)
    side = curve([(.70, 60), (1.05, 66), (1.14, 50), (1.30, 25), (1.33, 24)])
    panel(b, rows, .735, 1.045, 10, lambda z: -90 - side(z), lambda z: -90 + side(z), 24, .004, .004, OVER, ALL)
    panel(b, rows, 1.045, 1.325, 10, lambda z: -90 - side(z), lambda z: -90 + side(z), 24, .004, .004, OVER, ALL)
    b.band(rows, 1.020, 1.050, .010, OVER, UPPER_BODY, 48)           # waist tie
    panel(b, rows, .855, .965, 5, -126, -54, 16, .008, .004, OVER, ALL)                                                      # pocket
    panel(b, rows, .957, .968, 1, -127, -53, 16, .009, .005, TRIM, ALL)
    for s in (-1, 1):                                                # straps over the shoulders, crossed low on the back
        panel(b, rows, 1.31, 1.418, 7, lambda z, s=s: -90 + s * curve([(1.31, 20), (1.395, 34)])(z) - 5, lambda z, s=s: -90 + s * curve([(1.31, 20), (1.395, 34)])(z) + 5, 4, .004, .004, OVER, ["chest"])
        back = curve([(1.045, 30), (1.20, 27), (1.31, 28), (1.395, 34)])
        panel(b, rows, 1.045, 1.418, 15, lambda z, s=s: 90 + s * back(z) - 5, lambda z, s=s: 90 + s * back(z) + 5, 4, .004, .004, OVER, UPPER_BODY)
        a = 0 if s > 0 else 180                                      # and on across the top of each shoulder
        panel(b, rows, 1.402, 1.421, 2, a - 60, a + 60, 14, .004, .004, OVER, ["chest"])
    limbs(b, TUNIC, .262, .94, .95, cuff=(.045, .006))


def townsperson(b):
    """Builds boats on the quays of Longquay: a padded sleeveless coat against the wind, a wide sash, ankle boots."""
    rows = build_of(1.06, 1.05)
    b.stack(rows, TUNIC, ALL, sides=44, per=4)
    gap = curve([(.70, 26), (.95, 14), (1.05, 12), (1.20, 15), (1.40, 34)])
    for z0, z1 in ((.735, .850), (.850, .965), (1.105, 1.205), (1.205, 1.300), (1.300, 1.392)):                              # quilted in broad rows
        loops = []
        for i in range(6):
            u = i / 5
            z, puff = z0 + (z1 - z0) * u, .009 + .010 * math.sin(math.pi * u) ** .6
            g = gap(z)
            a = [rad(-90 + g + (360 - 2 * g) * k / 48) for k in range(49)]
            loops.append([surf(rows, z, q, puff if 0 < k < 48 else .006) for k, q in enumerate(a)] + [surf(rows, z, q, -.003) for q in reversed(a)])
        b.skin(loops, OVER, ALL if z1 < 1 else UPPER_BODY)
    b.band(rows, .955, 1.112, .0185, TRIM, UPPER_BODY, 48)           # sash
    b.band(rows, 1.028, 1.034, .0205, OVER, UPPER_BODY, 48)
    collar(b, TUNIC, .034, .008)
    limbs(b, TUNIC, .515, 1.05, 1.04, shoe=.10)


def elder(b):
    """Teaches children the charts and tells the old voyages: a long loose tunic, a woven stole, felt shoes."""
    rows = build_of(1.03, .97, [(.590, .246, .196, .002), (.68, .236, .184, .003), (.80, .222, .168, .003)])
    b.stack(rows, TUNIC, ALL, sides=44, per=4)
    b.band(rows, .592, .622, .0035, TRIM, ALL, 48)
    inner = curve([(.80, 9), (1.10, 9), (1.30, 15), (1.40, 27)])
    for s in (-1, 1):                                                # the stole hangs from the neck down both sides of the chest
        lo = lambda z, s=s: -90 + s * inner(z)
        hi = lambda z, s=s: -90 + s * (inner(z) + 25)
        panel(b, rows, .800, 1.398, 20, lo, hi, 10, .004, .007, OVER, ALL)
        for z in (.822, .846):
            panel(b, rows, z, z + .010, 1, lo, hi, 10, .008, .005, TRIM, ALL)
    garment(b, rows, 1.352, 1.428, 7, .004, .007, lambda z: inner(min(z, 1.40)) + 1, OVER, ["chest"])
    collar(b, OVER, .026, .013)
    limbs(b, TUNIC, .500, .95, .92, cuff=(.022, .003), wide=.10)


PEOPLE = {
    "resident": dict(dress=resident, tone="umber", size=.975, hair=None,
                     face=dict(width=.075, height=.112, jaw=.64, nose=dict(size=.0118, wide=10), mouth=dict(lips=.0025, smile=2.2), brows=dict(thick=1.6, el=24.5, arch=3), eyes=dict(h=.018), signs=beads(16, .0097)),
                     colors=((.13, .20, .15), (.60, .49, .33), (.16, .10, .065), (.10, .065, .04), (.78, .32, .03)),
                     move=dict(stride=1.0, cadence=1.02, gesture="open", energy=1.1, stance_width=1.05, toe_out=8, elbow=20, arm_out=9, seat_height=.42, hem_fix=.9)),
    "townsperson": dict(dress=townsperson, tone="sand", size=1.015, hair=None,
                        face=dict(width=.084, height=.106, jaw=.81, nose=dict(size=.015, wide=13), mouth=dict(wide=14.5), brows=dict(thick=2.7, arch=1.4, el=22), signs=beads(14, .0123, .012)),
                        colors=((.52, .42, .29), (.115, .17, .22), (.095, .085, .075), (.06, .04, .03), (.42, .10, .05)),
                        move=dict(stride=1.06, cadence=.96, sway=1.2, gesture="broad", gesture_size=1.1, stance_width=1.2, toe_out=11, elbow=18, arm_out=11, seat_height=.42, hem_fix=.9)),
    "elder": dict(dress=elder, tone="clay", size=.95, hair=(.46, .42, .38),
                  face=dict(width=.077, height=.109, jaw=.70, nose=dict(size=.0142), eyes=dict(h=.0158, open_up=34), brows=dict(el=20.5, thick=1.5, tilt=-3, arch=2), mouth=dict(smile=2.4, lips=.0012), signs=beads(17, .0080, .0105)),
                  colors=((.13, .055, .085), (.66, .58, .45), (.20, .14, .10), (.17, .12, .085), (.78, .32, .03)),
                  move=dict(stride=.80, cadence=.86, stoop=9, head_pitch=-3, run_stride=.75, bounce=.8, arm_swing=.75, foot_lift=.8, toe_off=36, gesture="open", gesture_size=.8, energy=.6, stance_width=1.1,
                            elbow=24, arm_out=11, seat_height=.42, hem_fix=.9)),
}


def person(name):
    p = PEOPLE[name]
    b = Body()
    p["dress"](b)
    names = ("Tunic", "Overgarment", "Trousers", "Shoes", "Trim")
    rig, body = b.build(f"Marowen{name.title()}", [material("Skin", (.5, .2, .1), .0, .60)] + [material(n, c, .0, .82) for n, c in zip(names, p["colors"])])
    k = p["size"]
    if k != 1:                                                       # a taller or shorter person: skeleton and clothes together
        body.data.transform(Matrix.Scale(k, 4))
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        for e in rig.data.edit_bones:
            e.use_connect = False
        ends = {e.name: (e.head * k, e.tail * k) for e in rig.data.edit_bones}
        for e in rig.data.edit_bones:
            e.head, e.tail = ends[e.name]
        bpy.ops.object.mode_set(mode="OBJECT")
    give_head(rig, body, p["tone"], p["face"], True, k, p["hair"])
    for tag in "LR":
        m = palm(tag)
        m.translation *= k
        attach(rig, f"Hand_{tag}", f"hand_{tag}", m)
    return rig


def bring_person(path, clip_, seconds, m):
    """A finished character from its .glb, standing in one of its clips."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    rig = next(o for o in new if o.type == "ARMATURE")
    for o in new:
        if o.type == "MESH" and o.data.shape_keys and o.data.shape_keys.animation_data:
            for t in o.data.shape_keys.animation_data.nla_tracks:
                t.mute = True
    act = next((t.strips[0].action, t.strips[0].action_slot) for t in rig.animation_data.nla_tracks if t.name == clip_)
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    rig.animation_data.action, rig.animation_data.action_slot = act
    bpy.context.scene.frame_set(int(round(seconds * 30)))
    held = {pb.name: pb.matrix_basis.copy() for pb in rig.pose.bones}
    rig.animation_data_clear()                                       # frozen, so everyone can hold another moment
    for n, q in held.items():
        rig.pose.bones[n].matrix_basis = q
    top = rig
    while top.parent:
        top = top.parent
    top.matrix_world = m @ top.matrix_world
    bpy.context.view_layer.update()
    return rig


if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "civilians"), exist_ok=True)
    sys.path.append(os.path.join(HERE, "..", "tools"))
    from movement import build
    path = lambda n: os.path.join(HERE, "civilians", f"marowen_{n}.glb")
    if "pictures" not in OPT:                                        # the models; add "pictures" for the renders
        for name in [OPT["only"]] if "only" in OPT else PEOPLE:      # only=elder builds one person
            reset()
            rig = person(name)
            parts = [o for o in rig.children_recursive if o.type == "MESH"]
            print(f"BUILD OK civilians/marowen_{name} triangles:", sum(len(q.vertices) - 2 for o in parts for q in o.data.polygons), "height: %.3f" % max((o.matrix_world @ v.co).z for o in parts for v in o.data.vertices))
            rig.animation_data_create()
            export_rig(rig, f"civilians/marowen_{name}", 100)
            write_tones(f"civilians/marowen_{name}")
            build(path(name), path(name), PEOPLE[name]["move"])
        sys.exit()
    reset()
    st = lounge()
    group = [bring_person(path("elder"), "Idle", 1.0, T((-1.20, 0, 0)) @ R(12, "Z")), bring_person(path("resident"), "Talk", 1.6, T((-.40, -.06, 0)) @ R(5, "Z")),
             bring_person(os.path.join(HERE, "marowen_crew.glb"), "Idle", .5, T((.42, 0, 0)) @ R(-4, "Z")), bring_person(path("townsperson"), "Idle", 2.2, T((1.24, 0, 0)) @ R(-12, "Z"))]
    for r, s in zip(group, (.4, .6, .15, .3)):
        express(r, smile=s)
    st.shoot("60_civilians", (0, -6.1, 1.30), (0, 0, .90), 56)
    if "close" in OPT:
        for i, x in enumerate((-1.20, -.40, .42, 1.24)):
            portrait(st, f"c60_{i}", (x + .25, -1.35, 1.62), (x, 0, 1.50), 62, (800, 900))
    for r in group:                                                  # at home: under the ribs of the ship's garden
        for o in [*r.children_recursive, r]:
            bpy.data.objects.remove(o)
    for o in list(st.col.objects):
        bpy.data.objects.remove(o)
    ship, parts = bring("open_horizon")
    sp = Stage(bloom=.2)
    sp.space_light()
    deck, _ = solid([parts["Garden"], *(o for k, o in parts.items() if k.startswith("Hull_"))])
    ground = lambda x, y: deck.ray_cast(Vector((x, y, 9.5)), Vector((0, 0, -1)), 12)[0].z
    y = -15.0
    z = ground(.35, y)
    r = bring_person(path("resident"), "Talk", 1.6, T((.35, y, z)) @ R(-14, "Z"))
    express(r, smile=.6)
    for dy, e in ((-3.4, 90), (.6, 120), (5, 160), (10, 200), (16, 240)):
        sp.lamp("POINT", e, (1, .85, .66), (-.6 if dy < 2 else 0, y + dy, z + 3.1), .5).data.use_shadow = dy == .6
    sp.lamp("POINT", 110, (1, .90, .78), (-1.5, y - 2.6, z + 2.3), .5)
    sp.lamp("POINT", 110, (1, .92, .82), (-.5, y - 2.0, z + 1.75), .3).data.use_shadow = False
    sp.shoot("61_civilians_home", (-.95, y - 3.1, z + 1.55), (.12, y + .4, z + .93), 27)
