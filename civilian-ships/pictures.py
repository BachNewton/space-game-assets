"""Pictures that bring several finished files together. They read the exported .glb files, so export the ships first.
run_blender.py pictures.py lineup|asteroid|docked|liveries|cabin [draft] [views=...] [out=...]"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from civkit import *
import shapes

CIV = "civilian-ships/"
HUMAN, PELLIN = "common-resolve/civilians/human_", "borrowed-fortune/civilians/pellin_"


def repaint(objects, culture):
    """Gives one imported ship its own copy of the three livery materials."""
    _, livery_, trim, drive = CULTURES[culture]
    new = {}
    for ob in objects:
        if ob.type != "MESH":
            continue
        for i, m in enumerate(ob.data.materials):
            kind = m.name.split(".")[0] if m else ""
            if kind not in ("Livery", "Livery_Trim", "Drive_Light"):
                continue
            if ob.data.users > 1:
                ob.data = ob.data.copy()
            if kind not in new:
                c = m.copy()
                b = c.node_tree.nodes["Principled BSDF"]
                rgb = {"Livery": livery_, "Livery_Trim": trim, "Drive_Light": drive}[kind]
                b.inputs["Base Color"].default_value = (*rgb, 1)
                if kind == "Drive_Light":
                    b.inputs["Emission Color"].default_value = (*rgb, 1)
                new[kind] = c
            ob.data.materials[i] = new[kind]


def lineup(st):
    st.space_light()
    held = ("Drive_Ignite", "FTL_Charge")
    for name, at in (("slow_and_certain", (-215, 60, 0)), ("../common-resolve/common_resolve", (-95, 10, -4)), ("the_scenic_route", (15, 0, 0)),
                     ("nearest_hand", (105, -20, -12)), ("stubborn_ounce", (175, -30, -6)), ("kitchen_table", (218, -75, -2)), ("every_half_hour", (243, -92, -2))):
        bring(CIV + name + ".glb", at, held)
    st.shoot("13_all_six_at_true_scale", (560, -620, 330), (28, -30, -10), 66)


def asteroid(st):
    st.sun((.45, .75, -.55), 4.2, (1, .90, .76))
    st.sun((-.7, .5, -.15), 1.7, (.75, .84, 1), 20)
    _, rock = bring("shared/asteroids/mined_out.glb", (0, 0, 0), (), lambda n: "LOD1" not in n and "LOD2" not in n and "LOD3" not in n)
    m = T((6, -128, 6)) @ R(180, "Z")
    top, o = bring(CIV + "stubborn_ounce.glb", m, ("Arm_P_Reach", "Arm_S_Reach", "Hand_Close", "Drive_Ignite", "Anchors_Deploy", "FTL_Charge"))
    for p, e in (((6, -84, 14), 26000), ((-12, -92, -4), 14000), ((22, -90, 2), 14000)):
        st.lamp("POINT", e, (1, .84, .60), p, 1.2)
    st.shoot("14_miner_at_work", (136, -236, 58), (2, -116, 1), 38)
    st.shoot("t_mouth", (62, -96, 30), (4, -88, 4), 36)
    st.shoot("t_far", (300, -420, 160), (0, -60, 0), 40)


def docked(st):
    st.space_light()
    _, s = bring("open-horizon/common_harbor.glb", (0, 0, 0), ("Berth_01_Gangway",) + tuple(n for n in OPT.get("held", "").split(",") if n))
    top, o = bring(CIV + "kitchen_table.glb", (0, 0, 0), ("ShopFront_Open", "FTL_Charge"))
    port = next(q for n, q in o.items() if n.startswith("Port_") and (q.matrix_world.translation.x < 0))
    x = float(OPT.get("x", 8.2))
    top.matrix_world = T(Vector((x, 70, -3.08)) - port.matrix_world.translation)
    bpy.context.view_layer.update()
    c = top.matrix_world.translation
    for n, q in s.items():
        if n.startswith("Berth_01") or n.startswith("Dock_01"):
            print("AT", n, [round(v, 2) for v in q.matrix_world.translation])
    print("AT trader", c, port.name, port.matrix_world.translation)
    st.lamp("POINT", 500, (1, .82, .58), c + Vector((3, -5, -1.2)), .4)
    st.shoot("15_trader_docked", c + Vector((15, -54, 36)), c + Vector((-7, 1, -1)), 40)
    st.shoot("t_far", (150, -60, 90), (0, 40, 0), 34)
    st.shoot("t_port", c + Vector((-6, -26, 5)), c + Vector((-7, -2, 0)), 34)


def liveries(st):
    st.space_light()
    for i, k in enumerate(("borrowed-fortune", "common-resolve", "lamp-unbroken", "still-reckoning")):
        _, o = bring(CIV + "kitchen_table.glb", ((i % 2) * 30 - 15, (i // 2) * -4, 11 - (i // 2) * 22), ("Drive_Ignite", "FTL_Charge"))
        repaint(o.values(), k)
    st.shoot("18_one_ship_four_liveries", (52, -96, 26), (0, -2, -.8), 42)


def cabin(st):
    st.sun((-.8, .3, -.35), 5, (1, .9, .76))
    _, o = bring(CIV + "every_half_hour.glb", (0, 0, 0), ())
    for y in (-8.0, -5.9, -2.6, 0, 2.6, 5.9, 8.0):
        st.lamp("POINT", 95, (1, .90, .76), (0, y, 1.45), .35)
    for y in (-3.6, -1.2, 1.2, 3.6):
        for x in (-1.6, 1.6):
            st.lamp("POINT", 26, (1, .90, .76), (x, y, 1.1), .3)
    kinds = [HUMAN + "elder.glb", HUMAN + "resident.glb", HUMAN + "townsperson.glb", PELLIN + "elder.glb", PELLIN + "townsperson.glb", PELLIN + "resident.glb"]
    k = 0
    seats = sorted((n for n in o if n.startswith("Seat_") and n not in ("Seat_01", "Seat_02")), key=lambda n: -o[n].matrix_world.translation.y)
    facing = [n for n in seats if o[n].matrix_world.translation.y < 0]
    for n in [facing[i] for i in (0, 3, 5, 6, 9, 10, 14)] + ["Seat_01"]:
        q = o[n].matrix_world
        p = q.translation
        person(kinds[k % 6], "Sit", 9, (p.x, p.y + (-.42 if not o_faces_aft(o[n]) else .42), p.z), 180 if o_faces_aft(o[n]) else 0)
        k += 1
    person(HUMAN + "resident.glb", "Talk", 1.2, (.1, .4, o["Stand_02"].matrix_world.translation.z), 160)
    st.shoot("7_ferry_cabin", (.1, 4.85, .85), (0, -4, -.05), 19)
    st.shoot("t_cab", (.55, -6.9, .75), (0, -10, .0), 18)


def o_faces_aft(e):
    """Empties point along their own -Y in Blender, whatever the file format did to them."""
    return (e.matrix_world.to_3x3() @ Vector((0, -1, 0))).y > 0


if __name__ == "__main__":
    reset()
    st = Stage()
    next(f for n, f in (("lineup", lineup), ("asteroid", asteroid), ("docked", docked), ("liveries", liveries), ("cabin", cabin)) if n in OPT)(st)
