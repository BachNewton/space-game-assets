"""Finished rooms and furniture for the Rimewatch: one shell builder and a set of props, shared by every interior.

A room's own frame: the doorway wall stands at y = 0, the room runs to y = length, x is across, z is up from the floor.
"""
import math

import bmesh
from mathutils import Matrix, Vector

import kit
from kit import *


def frame(at, right, up):
    r, u = Vector(right).normalized(), Vector(up).normalized()
    return Matrix.Translation(at) @ Matrix((r, u, r.cross(u))).transposed().to_4x4()


def walls(W, L, H):
    """Inward frames, X along the wall, Y up: front (doorway), back, left (+x) and right (-x)."""
    return {"front": frame((0, 0, 0), (-1, 0, 0), (0, 0, 1)), "back": frame((0, L, 0), (1, 0, 0), (0, 0, 1)),
            "left": frame((W / 2, L / 2, 0), (0, -1, 0), (0, 0, 1)), "right": frame((-W / 2, L / 2, 0), (0, 1, 0), (0, 0, 1))}


def clad(bm, m, x0, x1, H, mats=(GREY, FROST), rail=True):
    """Lined wall between x0 and x1: dado, upper lining, ribs, one coral line and a warm strip at the floor."""
    if x1 - x0 < .05:
        return
    c, w = (x0 + x1) / 2, x1 - x0
    flat(bm, m, rect(c, H / 2, w, H), 0, SLATE)
    if w < .3:
        return
    n = max(1, round(w / 1.3))
    for i in range(n):
        a, b = x0 + w * i / n + .03, x0 + w * (i + 1) / n - .03
        for y0, y1, mat in ((.14, 1.0, mats[0]), (1.10, H - .10, mats[1])):
            tile(bm, m, [(a, y0), (b, y0), (b, y1), (a, y1)], 0, .05, .03, mat)
    tile(bm, m, rect(c, 1.05, w, .05), 0, .06, .01, CORAL)
    tile(bm, m, rect(c, .07, w, .04), 0, .03, .01, CABIN)


def shell(bm, m, W, L, H, door=None, back=None, sides=(None, None)):
    """Floor plates, ceiling with lamps, and lined walls. door, back: (width, height) of an opening; sides: (centre, width, height)."""
    flat(bm, m, [(-W / 2, 0), (W / 2, 0), (W / 2, L), (-W / 2, L)], 0, SLATE)
    nx, ny = max(1, round(W / 1.25)), max(1, round(L / 1.25))
    for i in range(nx):
        for k in range(ny):
            tile(bm, m, rect(-W / 2 + W * (i + .5) / nx, L * (k + .5) / ny, W / nx - .03, L / ny - .03), 0, .015, .008, GREY)
    top = m @ frame((0, L / 2, H), (-1, 0, 0), (0, 1, 0))
    flat(bm, top, rect(0, 0, W, L), 0, GREY)
    for x in ((-W / 4, W / 4) if W > 3.4 else (0,)):
        for k in range(max(1, round(L / 2.4))):
            y = -L / 2 + L * (k + .5) / max(1, round(L / 2.4))
            tile(bm, top, rect(x, y, .34, 1.5 if L > 2 else L * .6), 0, .07, .03, SLATE)
            tile(bm, top, rect(x, y, .22, 1.36 if L > 2 else L * .5), .06, .085, .01, CABIN)
    f = {k: m @ v for k, v in walls(W, L, H).items()}
    holes = {"front": (0, *door) if door else None, "back": (0, *back) if back else None,
             "left": sides[0] and (L / 2 - sides[0][0], *sides[0][1:]), "right": sides[1] and (sides[1][0] - L / 2, *sides[1][1:])}
    for k, wall in f.items():
        w = W if k in ("front", "back") else L
        hole = holes[k]
        if not hole:
            clad(bm, wall, -w / 2, w / 2, H)
            continue
        c, a, h = hole
        clad(bm, wall, -w / 2, c - a / 2, H)
        clad(bm, wall, c + a / 2, w / 2, H)
        flat(bm, wall, rect(c, (h + H) / 2, a, H - h), 0, FROST)
        jamb(bm, wall, c, a, h)
    return f


def jamb(bm, wall, c, a, h):
    for s in (-1, 1):
        tile(bm, wall, rect(c + s * (a / 2 + .06), h / 2, .12, h), 0, .08, .02, CORAL)
    tile(bm, wall, rect(c, h + .05, a + .24, .10), 0, .08, .02, CORAL)
    tile(bm, wall, rect(c, h + .16, .5, .05), 0, .05, .01, SIGNAL)


def reveal(bm, m, c, a, h, depth):
    """Lined sides, head and sill of an opening that runs `depth` back (-y) from a room's front wall."""
    for s in (-1, 1):
        flat(bm, m @ frame((c + s * a / 2, -depth / 2, 0), (0, -s, 0), (0, 0, 1)), rect(0, h / 2, depth, h), 0, SLATE)
    flat(bm, m @ frame((c, -depth / 2, h), (-1, 0, 0), (0, 1, 0)), rect(0, 0, a, depth), 0, SLATE)
    flat(bm, m, rect(c, -depth / 2, a, depth), .001, CORAL)


def room_colliders(label, parent, m, W, L, H, door=None, back=None, sides=(None, None), t=.15):
    """Six boxes, with each opening left clear."""
    box = lambda n, c, s: collider(f"Collision_{label}_{n}", parent, box_points(c, s, m))
    box("Floor", (0, L / 2, -t / 2), (W + 2 * t, L, t))
    box("Ceiling", (0, L / 2, H + t / 2), (W, L, t))
    for n, y, hole in (("Front", -t / 2, door), ("Back", L + t / 2, back)):
        if not hole:
            box(n, (0, y, H / 2), (W, t, H))
            continue
        a, h = hole
        for s, q in ((1, "A"), (-1, "B")):
            box(n + q, (s * (W / 2 + a / 2) / 2, y, H / 2), (W / 2 - a / 2, t, H))
        box(n + "Top", (0, y, (H + h) / 2), (a, t, H - h))
    for s, n, hole in ((1, "Left", sides[0]), (-1, "Right", sides[1])):
        x = s * (W / 2 + t / 2)
        if not hole:
            box(n, (x, L / 2, H / 2), (t, L, H))
            continue
        c, a, h = hole
        box(n + "A", (x, (c - a / 2) / 2, H / 2), (t, c - a / 2, H))
        box(n + "B", (x, (c + a / 2 + L) / 2, H / 2), (t, L - c - a / 2, H))
        box(n + "Top", (x, c, (H + h) / 2), (t, a, H - h))


def leaf(name, parent, m, w, h, window=True):
    """One sliding door leaf, both sides finished, with its own collision. Frame m: X across, Y up from the sill, Z out."""
    bm = bmesh.new()
    block(bm, (0, h / 2, 0), (w, h, .08), GREY, None, .015)
    for s in (0, math.pi):
        f = Matrix.Rotation(s, 4, "Y")
        tile(bm, f, rect(0, h * .36, w * .92, .16), .04, .055, .01, CORAL)
        if window:
            tile(bm, f, rect(0, h * .68, w * .5, .46), .04, .055, .01, SLATE)
            flat(bm, f, rect(0, h * .68, w * .5 - .08, .38), .057, CABIN)
    ob = finish(bm, name, parent)
    ob.matrix_basis = m
    collider("Collision_" + name, ob, box_points((0, h / 2, 0), (w, h, .10)))
    return ob


def sliding_pair(prefix, clip, parent, m, a, h):
    """Two leaves closing an opening a wide; m: X across the opening, Y up, origin on the sill."""
    out = []
    for s, tag in ((1, "L"), (-1, "R")):
        ob = leaf(f"{prefix}_{tag}", parent, m @ Matrix.Translation((s * a / 4, 0, 0)), a / 2, h)
        home = ob.location.copy()
        animate(ob, clip, "location", [(1, home), (26, home + (m.to_3x3() @ Vector((s * a / 2 * .98, 0, 0))))])
        out.append(ob)
    return out


# ---------------------------------------------------------------- furniture, all on a frame m standing on the floor, front toward -y
def bench(bm, m, w, soft):
    block(bm, (0, 0, .20), (w, .42, .30), SLATE, m, .03)
    block(bm, (0, 0, .41), (w + .04, .48, .12), soft, m, .04)
    block(bm, (0, .24, .72), (w + .04, .10, .46), soft, m, .04)


def hearth(bm, m, k=1.0):
    """Warm hexagonal lamp every Rimewatch room is gathered round."""
    lathe(bm, m, [(0, .30 * k), (.10 * k, .30 * k), (.14 * k, .17 * k), (.52 * k, .15 * k), (.56 * k, .30 * k), (.64 * k, .30 * k)], [SLATE, SLATE, GREY, CORAL, CORAL], (None, SLATE), 6)
    lathe(bm, m, [(.64 * k, .24 * k), (.92 * k, .26 * k), (1.06 * k, .15 * k)], CABIN, (None, CABIN), 8)


def shelves(bm, m, w, h, rng, soft=None, rows=4):
    """Open store with rails that keep things in place; boxes of three sizes in the ship's colours."""
    for x in (-w / 2, w / 2):
        block(bm, (x, 0, h / 2), (.06, .42, h), SLATE, m, .01)
    for r in range(rows):
        z = .12 + (h - .2) * r / rows
        block(bm, (0, 0, z), (w, .42, .04), SLATE, m)
        tube(bm, m @ Vector((-w / 2, -.20, z + .14)), m @ Vector((w / 2, -.20, z + .14)), .012, CORAL, 6)
        x = -w / 2 + .08
        while x < w / 2 - .22:
            s = rng.uniform(.16, .34)
            s = min(s, w / 2 - .06 - x)
            mat = rng.choice([FROST, GREY, CORAL, GREY] + ([soft] * 2 if soft is not None else []))
            t = rng.uniform(.16, (h - .2) / rows - .10)
            block(bm, (x + s / 2, .02, z + .02 + t / 2), (s - .03, .30, t), mat, m, .02)
            x += s


def console(bm, m, w, screens=2, stand=False):
    """Control desk worked from -y. Standing height .98 m or seated .74 m."""
    h = .98 if stand else .74
    block(bm, (0, .14, (h - .06) / 2), (w * .8, .36, h - .06), GREY, m, .04)
    block(bm, (0, 0, h - .03), (w, .62, .06), FROST, m, .02)
    tile(bm, m, rect(0, -.30, w, .03), h - .06, h + .012, .005, CORAL)
    for i in range(screens):
        x = -w / 2 + w * (i + .5) / screens
        s = m @ Matrix.Translation((x, .20, h + .02)) @ Matrix.Rotation(math.radians(68), 4, "X")
        block(bm, (0, .20, 0), (w / screens - .10, .42, .04), SLATE, s, .01)
        flat(bm, s, rect(0, .20, w / screens - .18, .34), .022, CABIN if i % 2 == 0 else SIGNAL)
        for k in range(4):
            tile(bm, s, rect(0, .09 + k * .07, (w / screens - .3) * (.5 + .12 * (k * 7 % 5)), .018), .022, .026, 0, DARK)
        for a in range(4):
            for b in range(2):
                tile(bm, m, rect(x - .15 + a * .10, -.18 + b * .10, .07, .07), h, h + .02, .008, (GREY, CORAL, GREY, SLATE)[(a + b * 2 + i) % 4])


def stool(bm, m, soft, h=.46):
    lathe(bm, m, [(0, .24), (.04, .22), (.06, .05), (h - .10, .05), (h - .08, .20)], SLATE, (None, SLATE), 12)
    lathe(bm, m, [(h - .08, .20), (h - .02, .23), (h, .20)], soft, (soft, soft), 16)


def crate(bm, m, size, mat):
    x, y, z = size
    block(bm, (0, 0, z / 2), size, mat, m, .04)
    for s in (-1, 1):
        block(bm, (s * x * .32, 0, z / 2), (.06, y + .02, z + .02), SLATE, m, .01)


def cot(bm, m, soft, w=1.0, l=2.25, cover=None, pad=True):
    """Bed for a tall, broad sleeper: head toward +y, mattress top at .62 m, one warm cover folded at the waist."""
    block(bm, (0, 0, .10), (w * .55, l * .7, .20), SLATE, m, .03)
    block(bm, (0, 0, .34), (w, l, .28), GREY, m, .06)
    block(bm, (0, 0, .55), (w - .06, l - .06, .14), soft, m, .05)
    block(bm, (0, l / 2 + .04, .62), (w, .10, .84), FROST, m, .04)
    if pad:
        block(bm, (0, l / 2 - .28, .66), (w * .62, .36, .10), FROST, m, .045)
    if cover is not None:
        block(bm, (0, -l * .20, .60), (w + .03, l * .56, .10), cover, m, .04)
    for s in (-1, 1):
        tube(bm, m @ Vector((s * (w / 2 + .03), -l * .02, .74)), m @ Vector((s * (w / 2 + .03), l * .34, .74)), .022, CORAL, 8)
        for y in (0, l * .32):
            tube(bm, m @ Vector((s * (w / 2 + .03), y, .40)), m @ Vector((s * (w / 2 + .03), y, .74)), .018, SLATE, 6)


def pierced(bm, m, outline, holes, mat):
    """Convex wall with door openings (centre, width, sill, head), side by side. Returns the solid pieces, for colliders."""
    def clip(poly, keep):
        out = []
        for (xa, ya), (xb, yb) in zip(poly, poly[1:] + poly[:1]):
            da, db = keep(xa, ya), keep(xb, yb)
            if da >= 0:
                out.append((xa, ya))
            if da * db < 0:
                t = da / (da - db)
                out.append((xa + (xb - xa) * t, ya + (yb - ya) * t))
        return out
    pieces, left = [], -99
    for c, w, lo, hi in sorted(holes) + [(99, 0, 0, 0)]:
        a, b = c - w / 2, c + w / 2
        pieces.append(clip(clip(outline, lambda x, y: x - left), lambda x, y: a - x))
        if w:
            band = clip(clip(outline, lambda x, y: x - a), lambda x, y: b - x)
            pieces += [clip(band, lambda x, y: y - hi), clip(band, lambda x, y: lo - y)]
        left = b
    pieces = [q for q in pieces if len(q) > 2]
    for q in pieces:
        flat(bm, m, q, 0, mat)
    return pieces


def crew(at, turn_deg, spec, tilt=0.0, who="hallin_crew.blend"):
    """One of the crew, or a civilian from another saved figure, posed for a picture."""
    import os
    import bpy
    import hallin
    with bpy.data.libraries.load(os.path.join(HERE, who)) as (src, dst):
        dst.objects = [n for n in src.objects if not n.startswith(("Camera", "Key", "Rim", "Fill", "Studio", "Hand_"))]
    for ob in dst.objects:
        bpy.context.scene.collection.objects.link(ob)
    fig = hallin.Figure("aboard", [])
    fig.arm = next(o for o in dst.objects if o.type == "ARMATURE")
    for t in fig.arm.animation_data.nla_tracks:
        t.mute = True
    fig.pose(spec)
    fig.arm.location, fig.arm.rotation_euler = at, (math.radians(tilt), 0, math.radians(turn_deg))
    return dst.objects


def reaching(z=1.14, y=-.40, x=.29):
    """Standing with both hands forward at a control."""
    import hallin
    spec = hallin.standing()
    for tag in "LR":
        spec["arm_" + tag] = (hallin.side(tag, (x, y, z)), hallin.side(tag, (.7, .4, -.6)), hallin.side(tag, (-.05, -1, .05)), hallin.side(tag, (0, .1, -1)))
        spec["curl_" + tag] = 30
    return spec


def steady(ob, clip):
    """Even speed all through a turning clip, so it loops without a pause."""
    for t in ob.animation_data.nla_tracks:
        if t.name == clip:
            for st in t.strips:
                for fc in st.action.fcurves:
                    for k in fc.keyframe_points:
                        k.interpolation = "LINEAR"
