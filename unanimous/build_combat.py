"""Picture 21: Unanimous being fired on by a ship that isn't ready yet, and answering gently. Nothing here is exported.

    python ../tools/run_blender.py build_combat.py 21 [final]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hull
from kit import *

fresh()
ship = bring_in("unanimous.glb")
only("Drive_Ignite")
bpy.context.scene.frame_set(50)
bring_in("effects/shield.glb")
bpy.context.view_layer.update()
D = bpy.data.objects
where = lambda n: D[n].matrix_world.translation.copy()
fore = lambda n: (D[n].matrix_world.to_3x3() @ V((0, -1, 0))).normalized()

from mathutils.bvhtree import BVHTree
view, up = V((-.72, -.92, .20)).normalized(), V((0, 0, 1))
left = view.cross(up).normalized()
left = left if left.x < 0 else -left
eye = view * 2250 + V((0, 0, -40))
spot = view * 1080 + left * 400 + up * -190
other = bring_in("open_horizon.glb", os.path.join(FLEET, "open-horizon"))
other.matrix_world = Matrix.Translation(spot) @ R(158, "Z") @ R(12, "Y") @ R(-8, "X")
bpy.context.view_layer.update()
h = D["Hull"]
tree = BVHTree.FromPolygons([h.matrix_world @ v.co for v in h.data.vertices], [p.vertices for p in h.data.polygons])


def clear(n):
    """Aim of a node at the target: 0 when the ship's own hull is in the way."""
    d = (spot - where(n)).normalized()
    return 0 if tree.ray_cast(where(n) + fore(n) * 4, d)[0] else fore(n).dot(d)


def lay(root, a, b, wide):
    root.matrix_world = aim(a, b - a, (0, 0, 1)) @ R(-90, "X") @ Matrix.Diagonal((wide, (b - a).length, wide, 1))


best = lambda k, n: sorted((f"{k}_{i:02d}" for i in range(1, n + 1)), key=clear, reverse=True)
tr, muz, la = best("Tractor", 4)[0], best("Muzzle", 10)[:2], best("Launcher", 4)[0]
print("CHECK aim", [(n, round(clear(n), 2)) for n in (tr, *muz, la)])
lay(bring_in("effects/tractor_beam.glb"), where(tr), spot, 120)          # the Invitation holds it
for i, n in enumerate(muz):                                              # two Still Lances quiet its engines
    lay(bring_in("effects/beam.glb"), where(n), spot + V(((-18, -30, 2), (22, -32, 0))[i]), 9)
tp = bring_in("effects/torpedo.glb")                                     # and a Reminder follows, drawn larger than life to be seen
a = where(la)
p = a.lerp(spot, .80) + up * 70
tp.matrix_world = aim(p, spot - p, (0, 0, 1)) @ R(-90, "X") @ Matrix.Scale(5, 4)
st = Stage(lens=27, bloom=.4)
st.light((-.95, -.25, .9), (.9, .5, .3), tuple(view))
st.look_from(eye, V((0, 0, -30)) + left * 130, 27)
st.shoot("21_combat")
