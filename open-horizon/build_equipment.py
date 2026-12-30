"""Builds the Marowen crew's three hand tools, each its own .glb:
  hook_staff      boarding staff that locks open to twice its length (Staff_Extend)
  line_launcher   two-handed launcher that fires a stunning tether from a spool (Spool_Eject)
  survey_frame    folding frame with four corner sensors around a clear viewing pane (Frame_Open)

Run:  blender --background --factory-startup --python-exit-code 1 --python build_equipment.py [-- options, see kit.py]

Metres, origin at the main grip, working end along -Y. Put Grip_Main on the character's Hand empty: they share axes.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from marowen import *  # noqa: F403
from marowen_faces import LOOKS

reset()
tops = {}


def grip(name, top, p, forward, up):
    """Hand-shaped frame: -Y along the forearm, +Z toward the thumb."""
    y, z = -Vector(forward).normalized(), Vector(up).normalized()
    m = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    return empty(name, top, p, m, .05)


def rounded(bm, x0, x1, y0, y1, z0, z1, r, mat, end=None):
    """Bar along Y with softened long edges."""
    c = [(x1 - r, z1), (x1, z1 - r), (x1, z0 + r), (x1 - r, z0), (x0 + r, z0), (x0, z0 + r), (x0, z1 - r), (x0 + r, z1)]
    loft(bm, [[Vector((a + (x0 + x1 - 2 * a) * k, y, b + (z0 + z1 - 2 * b) * k)) for a, b in c] for y, k in ((y0, .06), (y0 + r * .5, 0), (y1 - r * .5, 0), (y1, .06))],
         lambda i, k: end if i is None and end is not None else mat)


# ---------------------------------------------------------------- boarding hook-staff
tops["hook_staff"] = top = empty("HookStaff")
bm = bmesh.new()
turned(bm, (0, .46, 0), (0, -.44, 0), ((0, .014), (.01, .021), (.05, .021), (.06, .0175), (.93, .0175), (.935, .0235), (.985, .0235), (1, .0205)), WHITE, 16)
for a, b in ((-.105, .105), (-.36, -.20)):                           # wrapped grips
    turned(bm, (0, b, 0), (0, a, 0), [(0, .0175)] + [((k + .5 * q) / 9 + .02, .0205 if q else .0190) for k in range(8) for q in (0, 1)] + [(1, .0175)], TAN, 14)
for y in (.44, -.42):
    ring(bm, (0, y, 0), (0, 1, 0), ((-.006, .0195), (.006, .0195), (.006, .0245), (-.006, .0245)), GOLD, 16)
rod(bm, (0, -.40, .021), (0, -.40, .029), .007, DARK, 10)            # lock button
rod(bm, (0, .455, 0), (0, .475, 0), .012, SHELL, 12)
soften(finish(bm, "StaffBody", top), 35)
bm = bmesh.new()                                                     # sliding half with the hook head
turned(bm, (0, .36, 0), (0, -.50, 0), ((0, .0115), (.02, .0135), (.98, .0135), (1, .0125)), SHELL, 14)
turned(bm, (0, -.462, 0), (0, -.545, 0), ((0, .0215), (.15, .0255), (.75, .0255), (1, .0175)), WHITE, 16)
ring(bm, (0, -.50, 0), (0, 1, 0), ((-.004, .025), (.004, .025), (.004, .0275), (-.004, .0275)), DRIVE, 16)
loft(bm, [[Vector((x, y, z)) for x, z in ((w, 0), (0, h), (-w, 0), (0, -h))] for y, w, h in ((-.54, .010, .016), (-.60, .010, .019), (-.66, .006, .012), (-.705, .001, .002))], lambda i, k: SHELL)
path = [(-.548, .012, .013), (-.560, .045, .013), (-.562, .078, .012), (-.548, .106, .011), (-.520, .120, .009), (-.490, .116, .006), (-.474, .106, .002)]   # hook, curling back
loops = []
for i, (y, z, w) in enumerate(path):
    y0, z0, _ = path[max(i - 1, 0)]
    y1, z1, _ = path[min(i + 1, len(path) - 1)]
    t = Vector((0, y1 - y0, z1 - z0)).normalized()
    n = Vector((0, -t.z, t.y))
    c = Vector((0, y, z))
    loops.append([c + n * w * 1.25, c + Vector((.0058 * min(1, w / .008), 0, 0)), c - n * w, c - Vector((.0058 * min(1, w / .008), 0, 0))])
loft(bm, loops, lambda i, k: WHITE)
turned(bm, (0, -.553, -.010), (0, -.556, -.044), ((0, .012), (.7, .010), (1, .013)), TAN, 10)           # hammer pad
slide = soften(finish(bm, "StaffSlide", top), 35)
collision("Collision_StaffBody", top, -.025, .025, -.45, .47, -.025, .025)
collision("Collision_StaffSlide", slide, -.03, .03, -.70, .35, -.045, .125)
grip("Grip_Main", top, (0, 0, 0), (0, 0, -1), (0, -1, 0))
grip("Grip_Off", top, (0, -.28, 0), (0, 0, -1), (0, -1, 0))
empty("Holster", top, (0, .22, 0), size=.05)
aim_marker("Tip", slide, (0, -.705, 0), (0, -1, 0), .05)

# ---------------------------------------------------------------- line launcher
tops["line_launcher"] = top = empty("LineLauncher")
bm = bmesh.new()
rounded(bm, -.036, .036, -.30, .10, .045, .125, .014, WHITE)         # receiver
rounded(bm, -.030, .030, -.20, .06, .120, .142, .008, TAN)           # sight rail
loft(bm, [[Vector((x * w, y, z0 if zz < 0 else z1)) for x, zz in ((1, 1), (1, -1), (-1, -1), (-1, 1))]       # stock
          for y, w, z0, z1 in ((.09, .022, .060, .118), (.115, .020, .056, .114), (.150, .022, .022, .116), (.170, .024, .008, .118))], lambda i, k: WHITE)
block(bm, -.025, .025, .168, .185, .005, .121, TAN)
loft(bm, [[Vector((a * .019, z * -.22 + .012 + b * .023, z)) for a, b in ((1, .5), (.5, 1), (-.5, 1), (-1, .5), (-1, -.5), (-.5, -1), (.5, -1), (1, -.5))]          # pistol grip
          for z in (.056, .02, -.05, -.075)], lambda i, k: TAN)
for a, b in (((0, -.030, .046), (0, -.045, .005)), ((0, -.045, .005), (0, -.070, .002)), ((0, -.070, .002), (0, -.092, .046))):    # trigger guard
    rod(bm, a, b, .0035, SHELL, 6)
rod(bm, (0, -.052, .046), (0, -.046, .018), .004, DARK, 6)
turned(bm, (0, -.29, .088), (0, -.585, .088), ((0, .030), (.10, .030), (.12, .023), (.80, .023), (.82, .031), (.97, .031), (1, .027)), SHELL, 18, DARK)      # barrel
ring(bm, (0, -.572, .088), (0, 1, 0), ((-.007, .030), (.007, .030), (.007, .034), (-.007, .034)), GOLD, 18)
turned(bm, (0, -.574, .088), (0, -.612, .088), ((0, .013), (.45, .013), (.5, .017), (1, .002)), DRIVE, 12)      # tether dart
for s in (-1, 1):
    rod(bm, (s * .024, -.30, .060), (s * .024, -.50, .070), .006, SHELL, 8)
turned(bm, (0, -.300, .054), (0, -.300, -.052), ((0, .017), (.08, .020), (.9, .019), (1, .016)), TAN, 12)       # forward grip
rounded(bm, -.016, .016, -.37, -.262, .046, .066, .005, SHELL)
block(bm, -.012, .012, -.02, .03, .141, .168, DARK)                  # ghost-ring sight and a front post
block(bm, -.003, .003, -.19, -.18, .141, .166, GOLD)
rounded(bm, -.066, .066, -.255, -.085, -.010, .052, .012, WHITE)     # spool housing, open below
for s in (-1, 1):
    rod(bm, (s * .060, -.17, .020), (s * .070, -.17, .020), .036, TAN, 18)
    rod(bm, (s * .068, -.17, .020), (s * .073, -.17, .020), .012, DRIVE, 12)
soften(finish(bm, "LauncherBody", top), 35)
bm = bmesh.new()                                                     # spool cassette: slides down and out
rod(bm, (-.056, 0, 0), (.056, 0, 0), .034, SHELL, 20)
for s in (-1, 1):
    rod(bm, (s * .050, 0, 0), (s * .058, 0, 0), .046, TAN, 20)
for i in range(6):
    x = -.040 + i * .016
    ring(bm, (x, 0, 0), (1, 0, 0), ((-.007, .034), (0, .0405), (.007, .034)), GOLD, 20)
block(bm, -.030, .030, -.014, .014, -.058, -.030, TAN)
spool = soften(finish(bm, "SpoolCassette", top, loc=(0, -.17, -.022)), 35)
collision("Collision_LauncherBody", top, -.07, .07, -.60, .185, -.01, .17)
collision("Collision_LauncherGrip", top, -.022, .022, -.02, .06, -.08, .05)
collision("Collision_Spool", spool, -.06, .06, -.046, .046, -.058, .046)
grip("Grip_Main", top, (0, .016, -.012), (0, -1, 0), (0, 0, 1))
grip("Grip_Off", top, (0, -.300, -.002), (0, -1, 0), (0, 0, 1))
empty("Holster", top, (0, .0, .125), size=.05)
aim_marker("Muzzle", top, (0, -.612, .088), (0, -1, 0), .05)

# ---------------------------------------------------------------- folding survey frame
tops["survey_frame"] = top = empty("SurveyFrame")
W, Hh = .170, .128                                                   # half width of one leaf's opening, half height


def leaf(bm, s):
    """One half of the frame. s is the side its outer edge lies on; the hinge line is x = 0."""
    x0, x1 = .004, W
    for z in (-1, 1):                                                # top and bottom bars
        rounded_bar(bm, Vector((s * x0, 0, z * Hh)), Vector((s * (x1 - .02), 0, z * Hh)))
    rounded_bar(bm, Vector((s * x1, 0, -Hh + .02)), Vector((s * x1, 0, Hh - .02)))
    for z in (-1, 1):
        rounded_bar(bm, Vector((s * (x1 - .022), 0, z * Hh)), Vector((s * x1, 0, z * (Hh - .022))))
        c = Vector((s * (x1 - .004), 0, z * (Hh - .004)))            # corner sensor
        turned(bm, c + Vector((0, .016, 0)), c + Vector((0, -.036, 0)), ((0, .017), (.12, .024), (.65, .024), (.8, .020), (1, .019)), TAN, 16)
        turned(bm, c + Vector((0, -.034, 0)), c + Vector((0, -.043, 0)), ((0, .015), (.6, .012), (1, .004)), DRIVE, 14)
    block(bm, s * .002, s * (x1 - .006), -.0015, .0015, -Hh + .006, Hh - .006, GLASS)
    for k in range(3):                                               # etched scale along the bottom of the pane
        block(bm, s * (.03 + k * .04), s * (.034 + k * .04), -.0025, .0025, -Hh + .010, -Hh + (.030 if k == 1 else .022), GOLD)


def rounded_bar(bm, a, b):
    rod(bm, a, b, .0095, WHITE, 10)


bm = bmesh.new()
leaf(bm, -1)
gx = -W - .047                                                       # handle outboard of the right-hand edge
turned(bm, (gx, 0, -.070), (gx, 0, .070), [(0, .0145), (.03, .0185)] + [(.1 + k * .1, .0180 if k % 2 else .0170) for k in range(9)] + [(.97, .0185), (1, .0145)], TAN, 14)
for z in (-.076, .076):
    rod(bm, (gx, 0, z * .92), (-W, 0, z), .0085, WHITE, 8)
rod(bm, (gx, 0, .070), (gx, 0, .082), .010, GOLD, 10)                # shutter button under the thumb
block(bm, gx + .020, -W - .012, -.012, .010, -.026, .026, DARK)      # small readout between handle and frame
block(bm, gx + .022, -W - .014, .009, .012, -.020, .020, DRIVE)
for z in (-.085, 0, .085):                                           # hinge knuckles
    rod(bm, (0, .012, z - .014), (0, .012, z + .014), .0075, SHELL, 10)
for v in bm.verts:
    v.co.x -= gx
base = soften(finish(bm, "FrameBase", top), 35)
bm = bmesh.new()
leaf(bm, 1)
for z in (-.045, .045):
    rod(bm, (0, .012, z - .014), (0, .012, z + .014), .0075, SHELL, 10)
for v in bm.verts:
    v.co.y -= .012
wing = soften(finish(bm, "FrameWing", top, loc=(-gx, .012, 0)), 35)
collision("Collision_FrameBase", top, -.02, -gx, -.045, .02, -.15, .15)
collision("Collision_FrameWing", wing, 0, W + .02, -.055, .008, -.15, .15)
grip("Grip_Main", top, (0, 0, 0), (0, -1, 0), (0, 0, 1))
grip("Grip_Off", wing, (W + .004, -.012, 0), (0, -1, 0), (0, 0, 1))
empty("Holster", top, (-gx - W * .5, 0, 0), size=.05)
aim_marker("Sensor", top, (-gx, -.04, 0), (0, -1, 0), .05)

for top in tops.values():
    unwrap(top.children_recursive)
clip(slide, "Staff_Extend", "location", 1, [(0, 0), (.35, -.80)])
clip(spool, "Spool_Eject", "location", 2, [(0, -.022), (.5, -.150)])
clip(wing, "Frame_Open", "rotation_euler", 2, [(0, rad(179)), (.7, 0)])
for name, top in tops.items():
    export(name, top)
    report(top, name)

# ---------------------------------------------------------------- renders: laid out, then in use
if __name__ == "__main__":
    import build_character
    st = lounge()
    pose("Staff_Extend", "Frame_Open")
    bench = bmesh.new()
    block(bench, -1.05, 1.05, -.36, .36, .80, .85, 0)
    link(bpy.data.objects.new("Bench", bpy.data.meshes.new("Bench")), None)
    bench.to_mesh(bpy.data.meshes["Bench"])
    bpy.data.meshes["Bench"].materials.append(material("Bench", (.16, .15, .14), 0, .6))
    tops["hook_staff"].matrix_world = T((.50, -.20, .885)) @ R(-90, "Z") @ R(90, "Y")
    tops["line_launcher"].matrix_world = T((-.33, .16, .99)) @ R(-80, "Z")
    tops["survey_frame"].matrix_world = T((.42, .14, 1.02)) @ R(24, "Z")
    bpy.context.view_layer.update()
    for name in ("hook_staff", "survey_frame"):                      # both rest on the bench
        lows = [(o.matrix_world @ Vector(c)).z for o in tops[name].children_recursive if o.type == "MESH" and not o.name.startswith("Collision") for c in
                (v.co for v in o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices)]
        tops[name].matrix_world = T((0, 0, .851 - min(lows))) @ tops[name].matrix_world
    stand_ = bmesh.new()                                             # two pegs carry the launcher clear of the bench
    m = tops["line_launcher"].matrix_world
    for y in (-.27, .12):
        p = m @ Vector((0, y, .05))
        rod(stand_, (p.x, p.y, .85), p, .012, SHELL, 10)
    pegs = finish(stand_, "Pegs", None)
    key = st.lamp("AREA", 26, (1, .94, .85), (-1.2, -1.4, 2.2), 1)
    key.rotation_euler = Vector((1.2, 1.5, -1.3)).to_track_quat("-Z", "Y").to_euler()
    st.shoot("19_equipment", (.30, -2.75, 1.95), (0, 0, .93), 50)
    bpy.data.objects["Bench"].hide_render = pegs.hide_render = True

    rigs = {}
    for name, x, turn in (("hook_staff", -1.0, 14), ("line_launcher", 0, 0), ("survey_frame", 1.0, -14)):
        rig, body, clips = build_character.make(f"Crew_{name}", *LOOKS[len(rigs)])
        rig.animation_data_clear()
        rigs[name] = rig, body
        p = stand(1)
        if name == "hook_staff":                                     # at the ready, hook up and forward
            pose_rig(rig, p)
            item = T((-.17, -.27, .98)) @ Vector((.22, -.52, .82)).to_track_quat("-Y", "Z").to_matrix().to_4x4()
            hands = [("R", "Grip_Main", (-1, .5, -.6)), ("L", "Grip_Off", (.8, .3, -1))]
        elif name == "line_launcher":
            p["chest"] = [(X, 4), (Z, -46)]
            p["head"] = [(X, 4), (Z, 42)]
            pose_rig(rig, p)
            item = T((-.095, -.364, 1.245)) @ R(32, "Z")
            hands = [("R", "Grip_Main", (-.8, .2, -1)), ("L", "Grip_Off", (.6, .0, -1))]
        else:
            p["head"] = [(X, 8)]
            pose_rig(rig, p)
            item = T((-.21, -.38, 1.36)) @ R(10, "X")
            hands = [("R", "Grip_Main", (-.6, .1, -1)), ("L", "Grip_Off", (.6, .1, -1))]
        top = tops[name]
        for tag, mark, elbow in hands:
            top.matrix_world = Matrix()
            bpy.context.view_layer.update()
            g = next(o for o in top.children_recursive if o.name.split(".")[0] == mark).matrix_world.copy()
            miss = place_hand(rig, tag, item @ g, elbow)
            print(f"CHECK {name} {mark}: hand misses the grip by {miss * 1000:.0f} mm")
        spot = T((x, 0, 0)) @ R(turn, "Z")
        rig.matrix_world = spot
        top.matrix_world = spot @ item
        bpy.context.view_layer.update()
        a, _ = solid([body])
        deep = 0.0
        me = [o for o in top.children_recursive if o.type == "MESH" and not is_helper(o)]
        for o in me:
            for v in o.data.vertices:
                w = o.matrix_world @ v.co
                at, n, _, dist = a.find_nearest(w)
                if n and (w - at).dot(n) < 0 and dist < .05:
                    deep = max(deep, dist)
        print(f"CHECK {name}: deepest contact with the body {deep * 1000:.0f} mm")
    st.shoot("20_equipment_held", (0, -6.6, 1.5), (0, 0, 1.15), 50)
    if "close" in OPT:
        st.shoot("c11_staff", (-1.75, -1.6, 1.3), (-1.2, -.2, 1.05), 60)
        st.shoot("c12_launcher", (-.9, -1.7, 1.5), (-.05, -.35, 1.2), 60)
        st.shoot("c13_frame", (.6, 1.1, 1.9), (1.0, -.4, 1.35), 40)
    for rig, body in rigs.values():
        for o in [*rig.children_recursive, rig]:
            bpy.data.objects.remove(o)
    pose()
    for top in tops.values():
        top.matrix_world = Matrix()
    bpy.data.objects.remove(pegs)
    bpy.data.objects.remove(bpy.data.objects["Bench"])
    save("marowen_equipment")
