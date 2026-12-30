"""Shared pieces for the engine room and the medical bay: railings, screens, doors and crew for the pictures."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *  # noqa: E402,F403
from heads import tint  # noqa: E402


def railing(bm, pts, z, height=1.0, gap=1.5):
    """Padded top rail, brass knee rail and posts along a line of floor points."""
    pts = [Vector((p[0], p[1], z)) for p in pts]
    for a, b in zip(pts, pts[1:]):
        rod(bm, a + Vector((0, 0, height)), b + Vector((0, 0, height)), .032, OX, 8)
        for k in (.18, .55):
            rod(bm, a + Vector((0, 0, height * k)), b + Vector((0, 0, height * k)), .016, BRASS, 6)
        n = max(1, round((b - a).length / gap))
        for i in range(n + 1):
            rod(bm, a.lerp(b, i / n), a.lerp(b, i / n) + Vector((0, 0, height)), .024, ASH, 6)


def readout(bm, fr, u, v, w, h, seed, a=None, b=None):
    """Abstract readout: bars, traces or a dial on a dark face, never letters."""
    a, b = EMBER if a is None else a, WINDOW if b is None else b
    r = random.Random(seed)
    plate(bm, fr, u, v, w + .05, h + .05, .022, IRON, .008, base=0)
    plate(bm, fr, u, v, w, h, .026, SOOT, .002, base=0)
    if seed % 3 == 0:
        for i in range(6):
            k = r.uniform(.25, .9)
            plate(bm, fr, u + (i - 2.5) * w / 6.6, v - h * .42 + h * .42 * k, w / 11, h * .84 * k, .030, a if i != 2 else b, .001, base=.02)
    elif seed % 3 == 1:
        for i in range(4):
            k = r.uniform(.4, .92)
            plate(bm, fr, u - w * .46 + w * .46 * k, v + (i - 1.5) * h * .22, w * .92 * k, h * .08, .030, a if i % 2 else b, .001, base=.02)
    else:
        turned(bm, fr @ Matrix.Translation((u, v, .02)), [(h * .40, 0), (h * .40, .009), (h * .33, .009), (h * .33, .004)], a, 18, caps=(SOOT, SOOT))
        plate(bm, fr, u + w * .36, v, w * .10, h * .7, .030, b, .001, base=.02)


def sliding_door(name, parent, loc, slide, clip, width=1.5, height=2.2, facing=-Y, mats=(SCORCH, IRON)):
    """A pressure door leaf with its collision and clip. loc is the middle of the sill."""
    bm = bmesh.new()
    m = frame((0, 0, 0), facing, Z)
    for fr in (m, m @ Matrix.Rotation(math.pi, 4, "Y")):
        plate(bm, fr, 0, 0, width, height, .05, mats[0], .02, base=0)
        plate(bm, fr, 0, .08, width * .72, height * .74, .062, mats[1], .02, base=0)
        plate(bm, fr, 0, .52, .36, .30, .070, WINDOW, .012, base=0)
        for v in (-.92, -.02):
            plate(bm, fr, 0, v, width * .9, .09, .070, BRASS, .012, base=0)
    ob = finish(bm, name, parent)
    shut_ = Vector(loc) + Vector((0, 0, height / 2))
    along_y = abs(Vector(facing).x) > .5
    helper_box("Collision_" + name, (-.07, .07) if along_y else (-width / 2, width / 2), (-width / 2, width / 2) if along_y else (-.07, .07), (-height / 2, height / 2), ob)
    ob.location = shut_
    key(ob, "location", ((1, shut_), (31, shut_ + Vector(slide))))
    to_track(ob, clip)
    ob.location = shut_
    return ob


class Crew:
    """Crew for the pictures, posed from the clips of the finished character file."""

    def __init__(self, filename="brannoc_crew.glb"):
        self.placed = 0
        had = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, filename))
        self.came = [o for o in bpy.data.objects if o not in had]
        self.rig = next(o for o in self.came if o.type == "ARMATURE")
        self.skins = [o for o in self.came if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)]
        self.strips = {t.name: (t.strips[0].action, t.strips[0].action_slot, t.strips[0].frame_start) for t in self.rig.animation_data.nla_tracks}
        for o in self.came:
            o.hide_render = True

    def put(self, clip, f, loc, yaw=0.0, lying=False, tone=None):
        r = self.rig.copy()
        bpy.context.scene.collection.objects.link(r)
        r.hide_render = False
        r.animation_data_clear()
        r.animation_data_create()
        act, slot, t0 = self.strips[clip]
        st = r.animation_data.nla_tracks.new().strips.new("pose", 1, act)
        st.action_slot = slot
        a0 = act.frame_range[0]
        st.action_frame_start, st.action_frame_end = a0 + f, a0 + f + .5      # holds one pose
        st.frame_start, st.extrapolation = 1, "HOLD"
        r.rotation_mode = "XYZ"
        r.location, r.rotation_euler = loc, (math.radians(-90) if lying else 0, 0, yaw)
        for o in self.skins:
            c = o.copy()
            bpy.context.scene.collection.objects.link(c)
            c.hide_render = False
            c.parent = r
            c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
            for m in c.modifiers:
                if m.type == "ARMATURE":
                    m.object = r
            tint([c], tone or ("red", "rust", "ochre", "iron")[self.placed % 4])
        self.placed += 1
        return r


def fits(label, boxes, solids):
    """Prints which parts person-sized boxes hit."""
    made = [helper_box("tmp", xs, ys, zs, None) for xs, ys, zs in boxes]
    bpy.context.view_layer.update()
    print("WALK CHECK", label, clashes(trees(made), trees(solids)) or "clear")
    for o in made:
        bpy.data.objects.remove(o)
