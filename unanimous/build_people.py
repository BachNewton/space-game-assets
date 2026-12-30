"""Pictures of the Joined: 8 to 11, 20, 22 to 24.   run_blender.py build_people.py 8 9 10 11 20 22 23 24 [final]"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *


def person(file, M, clip, frame_=1, face={}):
    """Brings someone in, frozen at one moment of a clip."""
    r = bring_in(file)
    r.matrix_world = M
    rig = r if r.type == "ARMATURE" else next(o for o in r.children_recursive if o.type == "ARMATURE")
    for tr in rig.animation_data.nla_tracks:
        tr.mute = tr.name != clip
        if tr.name == clip:
            s = tr.strips[0]
            k = min(frame_, s.frame_end) - 1
            a, b = s.frame_start, s.frame_end
            s.frame_start, s.frame_end = a - k, b - k                              # frame 1 of the scene shows this moment
    for o in r.children_recursive:
        if o.type == "MESH" and o.data.shape_keys:
            for q in o.data.shape_keys.key_blocks[1:]:
                q.value = face.get(q.name, 0)
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    return r, rig


def points(*roots):
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for r in roots:
        for o in [r, *r.children_recursive]:
            if o.type == "MESH" and not o.hide_render:
                e = o.evaluated_get(dg)
                me = e.to_mesh()
                out += [o.matrix_world @ v.co for v in list(me.vertices)[::7]]
                e.to_mesh_clear()
    return out


CREW = "joined_{}_crew.glb".format
if any(wanted(n) for n in ("8_crew_front", "9_crew_back", "10_crew_face", "11_crew_greeting")):
    for name in ("8_crew_front", "9_crew_back", "10_crew_face", "11_crew_greeting"):
        if not wanted(name):
            continue
        fresh()
        st = Stage(lens=70, bloom=.1).studio(name != "10_crew_face")
        if name[0] in "89":
            rs = [person(CREW(k), T(x, y, 0) @ R(a, "Z"), "Idle", 1)[0] for k, x, y, a in (("marowen", -.78, .25, 0), ("human", 0, 0, 0), ("selvane", .78, .25, 0))]
            back = name[0] == "9"
            st.person((.28, -1, .06) if not back else (-.45, 1, .10), (.8, -.7, .8) if not back else (.7, .8, .8), (-.7, .6, .6) if not back else (-.8, -.4, .6), points(*rs), .93)
        elif name[:2] == "10":
            for k, x, y, a in (("marowen", -.42, .10, 12), ("human", 0, 0, 4), ("selvane", .42, .10, -6)):
                person(CREW(k), T(x, y, 0) @ R(a, "Z"), "Idle", 1)
            st.floor.rotation_euler.z = 0
            st.light((.75, -.8, .7), (-.8, .6, .5), (.2, -1, .1))
            st.look_from((.26, -2.1, 1.66), (0, 0, 1.60), 60)
        else:
            a, rig = person(CREW("human"), T(), "Greeting", 34, dict(viseme_E=.55, smile=.35))
            st.person((.32, -1, .05), (.8, -.7, .8), (-.7, .6, .6), points(a))
        st.shoot(name)

if wanted("20_equipment_held"):
    fresh()
    st = Stage(lens=70, bloom=.15).studio()
    a, rig = person(CREW("selvane"), T(), "Aim", 20)
    tool = bring_in("discerner.glb")
    grip = rig.matrix_world @ rig.pose.bones["hand_R"].head + V((.029, -.072, 0))       # movement.py's aim point, inside the curled fingers
    tool.matrix_world = T(*grip)
    st.person((-.9, -1, .10), (.3, -1, .8), (.6, .7, .6), points(a, tool))
    if "close" in PICK:
        st.look_from(grip + V((-.55, -.7, .25)), grip, 55)
    st.shoot("20_equipment_held")

if "hem" in PICK:
    fresh()
    st = Stage(lens=70, bloom=.1).studio(False)
    for i, clip in enumerate(("Idle", "Aim", "Walk", "Sit")):
        person(CREW("human"), T(i * .75 - 1.1, 0, 0), clip, 20 if clip != "Sit" else 999)
    st.light((.75, -.8, .7), (-.8, .6, .5), (.2, -1, .1))
    st.look_from((.1, -3.2, .95), (0, 0, .82), 42)
    st.shoot("close_hem")
    st.look_from((1.9, -1.3, .95), (1.15, -.1, .72), 60)
    st.shoot("close_sit")
    st.look_from((.35, -1.5, .95), (-.3, 0, .85), 50)
    st.shoot("close_aim")

for name, view, key, rim in (("22_eva_front", (.32, -1, .07), (.8, -.7, .8), (-.7, .6, .6)), ("23_eva_back", (-.42, 1, .14), (.7, .8, .8), (-.8, -.4, .6))):
    if wanted(name):
        fresh()
        st = Stage(lens=70, bloom=.12).studio()
        a, rig = person("joined_eva.glb", T(), "EVA_Float", 1)
        pts = points(a)
        st.floor.location.z = min(p.z for p in pts)
        st.person(view, key, rim, pts)
        st.shoot(name)

if wanted("24_eva_spacewalk"):
    fresh()
    ship = bring_in("unanimous.glb")
    lock = next(o for o in ship.children_recursive if o.name == "Airlock_01")
    M = lock.matrix_world.copy()
    only("Airlock_01_Open")
    for o in ship.children_recursive:
        for tr in o.animation_data.nla_tracks if o.animation_data else ():
            if not tr.mute:                                                        # already open
                tr.strips[0].frame_start, tr.strips[0].frame_end = tr.strips[0].frame_start - 300, tr.strips[0].frame_end - 300
    out = (M.to_3x3() @ V((0, -1, 0))).normalized()
    up = (M.to_3x3() @ V((0, 0, 1))).normalized()
    x = (M.to_3x3() @ V((1, 0, 0))).normalized()
    print("CHECK airlock", M.translation[:], out[:], up[:])
    st = Stage(lens=30, bloom=.3)
    st.fill.data.energy = .7
    O = M.translation
    face = lambda p, side, fwd: frame(p, (-V(fwd)).cross(up).normalized() * 1, -V(fwd), up)
    for p, fwd, clip, fr in ((O + out * 3.6 + x * 2.2 + up * .5, -x - out * .3, "EVA_Float", 40), (O + out * 5.2 - x * 1.4 + up * 1.3, x * .8 - out, "EVA_Reach", 48)):
        f = (V(fwd) - up * V(fwd).dot(up)).normalized()
        q = frame(p - up * .95, up.cross(-f).normalized() * -1, -f, up)
        if q.to_3x3().determinant() < 0:
            q = frame(p - up * .95, up.cross(-f).normalized(), -f, up)
        person("joined_eva.glb", q, clip, fr)
    st.light(tuple(out + up * .9 + x * .7), tuple(-x + up * .3), tuple(out))
    st.point(O + out * .8 + up * .9, 60, (1, .8, .8), .5)
    st.look_from(O + out * 4.4 + x * 8.2 + up * 1.5, O + out * 2.0 - x * 1.5 + up * .3, 26, tuple(up))
    st.shoot("24_eva_spacewalk")
