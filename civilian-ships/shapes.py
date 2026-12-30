"""The main masses of all six ships in one place. As a script it draws them as black shapes, side by side:
run_blender.py shapes.py out=<folder>"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from civkit import *


def freighter():
    """Slow and Certain, 320 m: a plain command house, a straight keel with cargo hung on both sides, an engine house."""
    return dict(
        head=Hull(-160, -118, [(-160, 9), (-157, 12.5), (-150, 14.5), (-126, 14.5), (-118, 11)],
                  [(-160, 4), (-156, 9), (-146, 14), (-134, 16), (-124, 16), (-118, 9)],
                  [(-160, 8), (-157, 11), (-148, 13), (-124, 12), (-118, 8)], n=[(-160, 3), (-145, 4.5), (-118, 5)], ny=30),
        keel=Hull(-122, 108, 4.6, 8, 7, n=7, ny=26, na=24),
        stern=Hull(100, 146, [(100, 13), (106, 19), (138, 19), (146, 16)], [(100, 9), (107, 15), (134, 15), (146, 11)],
                   [(100, 9), (107, 14), (138, 13), (146, 11)], n=5, ny=22))


UNIT_Y = [-94 + 29 * i for i in range(7)]                              # centres of the cargo bays
HOOPS = (-113.5, -21.5, 94.5)                                           # field coils stand between the bays


def liner():
    """The Scenic Route, 262 m: a long leaf-shaped hull and a promenade bridge arching over it, with open space between."""
    return dict(
        hull=Hull(-131, 131, [(-131, .8), (-118, 7), (-90, 14.5), (-45, 21), (5, 22), (60, 18), (105, 10), (131, 4)],
                  [(-131, .6), (-115, 4.0), (-60, 7), (0, 7.5), (70, 7), (131, 3)],
                  [(-131, .6), (-115, 4.5), (-60, 9), (0, 11), (60, 10), (131, 3)],
                  cz=[(-131, 7), (-110, 4), (-60, 0), (0, -1.5), (60, 0), (105, 5), (131, 12)], n=2.5, ny=50, na=36),
        arch=Hull(-101, 126, [(-101, 1.5), (-88, 6), (-50, 10.5), (0, 12), (55, 10.5), (105, 6.5), (126, 3)],
                  [(-101, 1), (-85, 3.2), (-30, 4.6), (40, 4.6), (110, 3.4), (126, 2)],
                  [(-101, 1), (-85, 3.0), (-30, 4.0), (40, 4.0), (110, 3.2), (126, 2)],
                  cz=[(-101, 6.5), (-80, 14.5), (-50, 25), (-15, 32), (20, 34), (55, 32), (88, 25.5), (112, 17), (126, 12)],
                  n=2.6, ny=50, na=28))


def miner():
    """Stubborn Ounce, 112 m with arms out: a stout body, a wide mouth, a cab on one shoulder."""
    return dict(
        body=Hull(-14, 40, [(-14, 13), (-9, 18), (5, 20), (28, 19), (40, 14)], [(-14, 7), (-8, 11), (10, 12), (30, 11), (40, 8)],
                  [(-14, 11), (-6, 14), (24, 13), (40, 8)], n=4.2, ny=26, na=36),
        cab=Hull(-20, -2, [(-20, 2.6), (-18, 4.4), (-12, 5.2), (-2, 4.2)], [(-20, 2), (-17, 4), (-10, 5), (-2, 4)], 4,
                 cx=9.5, cz=15.5, n=3, ny=16, na=24))


def trader():
    """Kitchen Table, 38 m: one roomy hull with a wheelhouse on its brow, carried inside a single great drive ring."""
    return dict(
        hull=Hull(-18.4, 12.5, [(-18.4, 2.6), (-17, 4.3), (-14, 5.5), (-6, 6.0), (2, 5.7), (8, 4.6), (12.5, 3.0)],
                  [(-18.4, 1.2), (-17, 2.8), (-13, 4.4), (-4, 4.8), (4, 4.6), (9, 3.9), (12.5, 2.7)],
                  [(-18.4, 2.4), (-17, 3.7), (-13, 4.5), (4, 4.5), (9, 3.7), (12.5, 2.6)], n=3.4, ny=34, na=36),
        cab=Hull(-15.6, -6.5, [(-15.6, 1.7), (-14.8, 2.4), (-11, 2.9), (-6.5, 1.8)], [(-15.6, .9), (-14.6, 1.9), (-11, 2.2), (-6.5, .7)], 2.2,
                 cz=5.4, n=3.2, ny=14, na=24))


RING = (7.2, 9.6)                                                      # trader's drive ring: place along Y, radius


def rescue():
    """Nearest Hand, 114 m: two fast hulls joined by a hospital deck, with a clear way through between them."""
    pod = lambda s: Hull(-57, 50, [(-57, .7), (-48, 3.2), (-30, 6), (0, 6.8), (30, 6.6), (50, 4.6)],
                         [(-57, .7), (-46, 4), (-25, 7), (30, 7.5), (50, 5)], [(-57, .7), (-46, 4.5), (-20, 8), (30, 8), (50, 5)],
                         cz=[(-57, -4), (-35, -1), (0, 0), (50, 0)], cx=s * 18.5, n=3, ny=44, na=28)
    return dict(
        port=pod(1), star=pod(-1),
        deck=Hull(-24, 34, [(-24, 8), (-19, 15), (-6, 22), (18, 23.5), (34, 17)], [(-24, 1.7), (-17, 3.6), (-4, 5), (20, 5), (34, 2.6)],
                  [(-24, 1.7), (-17, 3.3), (0, 4.2), (34, 2.6)], cz=[(-24, 10.5), (0, 12.2), (34, 12.5)], n=3.4, ny=30, na=36))


def ferry():
    """Every Half Hour, 20 m: the same at both ends, with a drive belt round its waist and four drums at the corners."""
    m = lambda pts: [(-y, v) for y, v in reversed(pts)] + pts
    return dict(
        hull=Hull(-10, 10, m([(5.5, 2.8), (8, 2.6), (9.4, 2.1), (10, 1.5)]), m([(6.4, 2.5), (8, 2.0), (9.2, 1.02), (10, .4)]),
                  m([(6.8, 2.2), (9, 1.45), (10, .6)]), cz=m([(7.0, 0), (9, -.32), (10, -.75)]), n=4.2, ny=36, na=36))


FERRY_PORT = 3.3                                                       # from the ferry's centre line to its collars


def rough(bm, which):
    """Main masses plus stand-ins for the big structures, for outline checks only."""
    for h in globals()[which]().values():
        h.mesh(bm, 0)
    if which == "freighter":
        for y in UNIT_Y:
            for s in (-1, 1):
                sblock(bm, s * 6, s * 23, y - 12.5, y + 12.5, -9, 9, 0, 1.5)
        for y in HOOPS:
            hoopring(bm, (0, y, 0), 26.5, 13.5, 6, ((-1.6, -1.2), (1.6, -1.2), (1.6, 1.2), (-1.6, 1.2)), 0)
        for x in (-10, 10):
            for z in (-6, 6):
                turned(bm, (x, 140, z), (x, 160, z), ((0, 4), (1, 6)), 0, 20)
    if which == "liner":
        for y, r in ((-38, 5), (-16, 7), (8, 8), (32, 7), (54, 5)):
            hoopring(bm, (0, y, 17.5), r, r, 2, ((-1.4, -1), (1.4, -1), (1.4, 1), (-1.4, 1)), 0)
        rod(bm, (0, -60, 14), (0, 78, 17), 1.4, 0)
        for y in (-38, 54):
            beam(bm, (0, y - 4, 4), (0, y + 4, 30), 1.2, 6, 0)
    if which == "miner":
        for s, d in ((1, 8), (-1, 0)):
            beam(bm, (s * 20, -6, 2), (s * 29, -32, 14 - d), 5, 6, 0)
            beam(bm, (s * 29, -32, 14 - d), (s * 17, -60, 2 - d), 4, 5, 0)
        turned(bm, (-17, -58, 2), (-17, -72, 1), ((0, 5.5), (.4, 6), (1, 1)), 0, 16)
        for s in (-1, 1):
            beam(bm, (17 + s * 3, -60, -6), (17 + s * 1.5, -72, -6), 1.5, 4, 0)
            capsule(bm, (s * 9, 18, 15), (s * 9, 38, 15), 6, 0, 20)
        sblock(bm, -14, 4, -8, 16, 8, 18, 0, 2)
        turned(bm, (6, 38, 0), (6, 50, 0), ((0, 6), (1, 8)), 0, 20)
        turned(bm, (-9, 38, 0), (-9, 46, 0), ((0, 4), (1, 5)), 0, 20)
    if which == "trader":
        hoopring(bm, (0, RING[0], 0), RING[1], RING[1], 2, ((-1.4, -.8), (1.4, -.8), (1.4, .8), (-1.4, .8)), 0)
        for a in range(4):
            d = Vector((math.cos(rad(45 + 90 * a)), 0, math.sin(rad(45 + 90 * a))))
            beam(bm, Vector((0, 6, 0)) + d * 3, Vector((0, RING[0], 0)) + d * RING[1], .9, 2, 0)
        turned(bm, (0, 11, 0), (0, 19, 0), ((0, 2.4), (1, 3.2)), 0, 20)
    if which == "rescue":
        for s in (-1, 1):
            turned(bm, (s * 18.5, 46, 0), (s * 18.5, 57, 0), ((0, 4), (1, 5)), 0, 20)
            beam(bm, (s * 18.5, 6, 4), (s * 18.5, 6, 12), 7, 40, 0)
        turned(bm, (0, 14, 16), (0, 14, 31), ((0, 4), (.6, 1.6), (.62, 3.4), (.95, 3.4), (1, 1)), 0, 16)
    if which == "ferry":
        hoopring(bm, (0, 0, 0), 2.85, 2.55, 4.2, ((-.8, -.1), (.8, -.1), (.8, .3), (-.8, .3)), 0)
        for sx in (-1, 1):
            for sz in (-1, 1):
                turned(bm, (sx * 1.9, -3.2, sz * 3.2), (sx * 1.9, 3.2, sz * 3.2), ((0, .75), (.2, .8), (.8, .8), (1, .75)), 0, 16)


if __name__ == "__main__":
    reset()
    names = ["freighter", "liner", "miner", "trader", "rescue", "ferry"]
    length = [322, 262, 124, 38, 114, 21]
    black = bpy.data.materials.new("Black")
    black.use_nodes = True
    n = black.node_tree.nodes["Principled BSDF"]
    n.inputs["Base Color"].default_value = (0, 0, 0, 1)
    n.inputs["Specular IOR Level"].default_value = 0
    for i, w in enumerate(names):
        for j, turn in enumerate((Matrix(), R(90, "X"), None)):
            bm = bmesh.new()
            rough(bm, w)
            s = 40 / length[i]
            m = {0: R(-90, "Z"), 1: R(-90, "Z") @ R(0, "X"), 2: Matrix()}[j]
            ob = part(bm, f"{w}{j}", None)
            ob.data.materials.clear()
            ob.data.materials.append(black)
            view = [R(90, "Z"), R(-90, "X") @ R(90, "Z"), R(-90, "X")][j]                 # top, side, front
            ob.matrix_world = T(((i % 2) * 130 + (0, 45, 90)[j] - 110, -(i // 2) * 32, 0)) @ Matrix.Scale(s, 4) @ view
    world = bpy.data.worlds.new("w")
    bpy.context.scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.8, .8, .8, 1)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    bpy.context.collection.objects.link(cam)
    cam.data.type, cam.data.ortho_scale, cam.location = "ORTHO", 270, (0, -32, 300)
    cam.data.clip_end = 1000
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 8
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 1600, 700
    sc.render.filepath = os.path.join(OPT["out"], "outlines.png")
    bpy.ops.render.render(write_still=True)
