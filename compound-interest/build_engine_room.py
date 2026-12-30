"""Builds Compound Interest's engine room: the drive core that feeds the eight coil columns outside, on two levels.

Run through the fleet queue:  run_blender.py build_engine_room.py [--draft] [--check] [--only 62_engine_room,...]
Origin: centre of the lower floor, bow along -Y. In the ship the floor lies at z = 2.20 on the centreline, so the eight
feeds and the eight upper arms leave the room exactly where the coil cage's own feeds and mounts meet the core hull.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_ship import *  # noqa: E402,F403
from build_ship import MATS  # noqa: E402
import ombrey  # noqa: E402

FLOOR_Z = 2.20                                       # the floor in ship coordinates
WALL, TALL = 12.0, 11.0                              # inner apothem, ceiling height
DECK2, INNER = 4.4, 8.7                              # gallery floor, gallery inner edge (apothem)
FEED, ARM = 5.6 - FLOOR_Z, 11.3 - FLOOR_Z            # heights of the coil feeds and of the yoke mounts
PACK, GAP, FOOT = 1.15, .51, 1.10                    # coil packs, as outside at about a third of the height
RINGS = (4.55, 7.45)                                 # rest heights of the two field rings
AXIS = Matrix.Rotation(math.pi, 4, "Z")


def flat(bm, F, pts, z0, z1, mat, top=None):
    """Deck plate: an outline in the frame's x and y, extruded upward."""
    a, b = ([bm.verts.new(F @ Vector((x, y, z))) for x, y in pts] for z in (z0, z1))
    n = len(pts)
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])).material_index = mat
    bm.faces.new(a[::-1]).material_index = mat
    bm.faces.new(b).material_index = mat if top is None else top


def rail(bm, pts, root=None, name=None, high=1.06):
    """Guard rail through floor points: posts, two bars and a kick plate, with collision to match."""
    P = [Vector(p) for p in pts]
    for a, b in zip(P, P[1:]):
        L = (b - a).length
        n = max(round(L / 1.5), 1)
        for z, w, m in ((high, .055, BRASS), (.56, .035, STEEL), (.09, .05, BURG)):
            beam(bm, I, a + Vector((0, 0, z)), b + Vector((0, 0, z)), w, m)
        for i in range(n + 1):
            p = a.lerp(b, i / n)
            beam(bm, I, p, p + Vector((0, 0, high)), .05, BRASS)
        if root:
            side = (b - a).cross(Vector((0, 0, 1))).normalized() * .05
            hull(f"Collision_Rail_{name}_{P.index(a) + 1}", root, [p + s * side + Vector((0, 0, z)) for p in (a, b) for s in (-1, 1) for z in (0, high)])


def wall(bm, F, y, half, z0, z1, hole=None, t=.24, mat=STEEL):
    """Flat wall facing local -y, with one optional opening (x0, x1, z0, z1)."""
    if hole is None:
        box(bm, F, (0, y + t / 2, (z0 + z1) / 2), (2 * half, t, z1 - z0), mat)
        return
    a, b, c, d = hole
    for x0, x1, h0, h1 in ((-half, a, z0, z1), (b, half, z0, z1), (a, b, d, z1), (a, b, z0, c)):
        if x1 - x0 > .01 and h1 - h0 > .01:
            box(bm, F, ((x0 + x1) / 2, y + t / 2, (h0 + h1) / 2), (x1 - x0, t, h1 - h0), mat)


def doorway(bm, F, y, z, root, n, w=1.6, h=2.3):
    """Double pressure door in a wall facing local -y, with a lit lobby behind it. Returns the two leaves with their travel."""
    for s in (-1, 1):
        box(bm, F, (s * (w / 2 + .10), y - .02, z + h / 2), (.20, .30, h + .1), BRASS)
        box(bm, F, (s * (w / 2 + .06), y + 1.0, z + h / 2), (.10, 1.6, h + .1), CREAM)
        beam(bm, F, (s * (w / 2 - .03), y + .5, z + 1.0), (s * (w / 2 - .03), y + 1.6, z + 1.0), .045, BRASS)
    box(bm, F, (0, y - .02, z + h + .10), (w + .4, .30, .20), BRASS)
    box(bm, F, (0, y - .18, z + h + .10), (.70, .04, .07), GOLD)
    box(bm, F, (0, y + 1.0, z - .05), (w, 1.7, .10), STEEL)
    box(bm, F, (0, y + 1.0, z + h + .05), (w, 1.7, .10), CREAM)
    box(bm, F, (0, y + 1.0, z + h - .02), (w * .6, 1.1, .05), LIGHT)
    box(bm, F, (0, y + 1.82, z + h / 2), (w + .3, .08, h + .1), BURG)
    prism(bm, F @ T(0, 0, z + h / 2 + .1), chamfered(w * .36, h * .40, .12), y + 1.74, y + 1.80, CREAM)
    leaves = []
    for s in (-1, 1):
        c = bmesh.new()
        prism(c, F @ T(s * w / 4, 0, z + h / 2), chamfered(w / 4, h / 2, .03), y + .06, y + .14, BURG)
        prism(c, F @ T(s * w / 4, 0, z + h * .62), chamfered(w / 8, h * .18, .04), y + .035, y + .165, CREAM)
        box(c, F, (s * .07, y + .10, z + 1.02), (.04, .16, .36), BRASS)
        ob = finish(c, f"Door_{n:02d}_{'A' if s < 0 else 'B'}", root, F @ Vector((s * w / 4, y + .10, z + h / 2)))
        hull(f"Collision_{ob.name}", ob, [F.to_3x3() @ p for p in corners(-w / 4, w / 4, -.05, .05, -h / 2, h / 2)])
        leaves.append((ob, F.to_3x3() @ Vector((s * w * .49, 0, 0))))
    hull(f"Collision_Lobby_{n}", root, corners(-w / 2, w / 2, y + 1.75, y + 1.9, z, z + h, F))
    hull(f"Collision_LobbyFloor_{n}", root, corners(-w / 2, w / 2, y, y + 1.9, z - .1, z, F))
    empty(f"Entry_{n:02d}", root, .6, F @ Vector((0, y - .02, z)), forward=F.to_3x3() @ Vector((0, 1, 0)))
    return leaves


def desk(bm, W, wide=2.2, seed=0):
    """Standing console. The operator is at the origin facing local -y; the top is 1.05 m up, sized for an Ombrey."""
    prof = [(-.40, .96), (-.40, 1.02), (-.74, 1.08), (-1.00, 1.34), (-1.10, 1.34), (-1.16, 1.26), (-1.16, 0), (-.72, 0), (-.72, .84), (-.60, .92)]
    side = [BRASS, SHADE, BURG, BRASS, BURG, BURG, STEEL, BURG, STEEL, STEEL]
    h = wide / 2
    skin(bm, [[W @ Vector((x, y, z)) for y, z in prof] for x in (-h, -h + .06, h - .06, h)], [[BRASS] * 10, side, [BRASS] * 10], BURG)
    P = W @ T(0, -.87, 1.21) @ R(-45, "X")
    D = W @ T(0, -.57, 1.052) @ R(-10, "X")
    n = max(int(wide / .75), 1)
    for i in range(n):
        x = (i + .5 - n / 2) * wide * .92 / n
        prism(bm, P @ T(x, 0, 0) @ R(90, "X"), chamfered(.32, .135, .03), -.004, .012, BRASS)
        prism(bm, P @ T(x, 0, 0) @ R(90, "X"), chamfered(.29, .11, .025), .0, .017, SHADE)
        for j in range(8):
            v = .03 + .15 * abs(math.sin(j * 1.4 + i * 2 + seed))
            box(bm, P, (x - .22 + j * .063, -.08 + v / 2, .019), (.038, v, .004), GOLD if j % 3 else LIGHT)
        for j in range(12):
            box(bm, D, (x - .25 + (j % 6) * .10, -.05 + .09 * (j // 6), .012), (.07, .055, .024), GOLD if (j * 5 + i + seed) % 11 == 0 else CREAM if j % 4 else BRASS)
    beam(bm, W, (-h + .05, -.38, 1.05), (h - .05, -.38, 1.05), .035, BRASS)


def pipe(bm, pts, r, mat, bands_=BRASS, seg=10):
    """Round pipe through points, with a flange at every joint."""
    P = [Vector(p) for p in pts]
    for a, b in zip(P, P[1:]):
        M = T(*a) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
        L = (b - a).length
        lathe(bm, [(r, 0), (r, L)], mat, seg, M)
        for z in ([.12, L - .12] if L > .8 else [L / 2]):
            lathe(bm, [(r * .9, z - .05), (r * 1.28, z - .05), (r * 1.28, z + .05), (r * .9, z + .05)], bands_, seg, M, closed=True)
    for p in P[1:-1]:
        box(bm, T(*p), (0, 0, 0), (r * 2.2,) * 3, bands_)


# ---------------------------------------------------------------- the machine
def core(root):
    bm = bmesh.new()
    lathe(bm, [(4.5, 0), (4.5, .18), (4.2, .42), (3.6, .42), (3.45, .95), (2.9, FOOT)], [BRASS, BURG, STEEL, CREAM, BRASS])
    lathe(bm, [(1.5, FOOT - .1), (1.5, TALL)], STEEL, 12)
    top = FOOT + 5 * PACK + 6 * GAP
    for j in range(5):                               # the same coil packs as on the columns outside
        z = FOOT + GAP + j * (PACK + GAP)
        prof = [(1.45, 0), (2.4, 0), (2.75, .10), (2.75, .32), (2.4, .40), (2.4, .75), (2.75, .83), (2.75, 1.05), (2.4, PACK), (1.45, PACK)]
        lathe(bm, [(r, z + h) for r, h in prof], [CREAM, BRASS, BRASS, SHADE, BURG, SHADE, BRASS, BRASS, CREAM])
        for k in range(8):                           # winding clips
            box(bm, face_rot(k), (0, 2.46, z + .575), (.9, .14, .30), BRASS)
            box(bm, face_rot(k), (0, 2.54, z + .575), (.6, .04, .10), GOLD)
    lathe(bm, [(2.9, top), (3.5, top + .15), (3.5, top + .55), (4.3, TALL - .25), (4.3, TALL)], [CREAM, BURG, BRASS, BURG])
    for k in range(8):
        C = corner_rot(k)
        beam(bm, C, (0, 3.13, .7), (0, 3.13, top + .3), .13, BRASS)              # tie rods the field rings ride on
        for z in (FOOT + .1, top):
            box(bm, C, (0, 3.05, z), (.36, .5, .18), STEEL)
        beam(bm, C, (0, 2.45, FEED), (0, 4.4, FEED), .18, BRASS, .46)
        beam(bm, C, (0, 4.4, FEED), (0, WALL * SEC + .2, FEED), .46, BRASS)      # feed out to this corner's column
        for r in (4.6, 7.6, 10.6):
            box(bm, C, (0, r, FEED), (.66, .16, .66), STEEL if r != 7.6 else CREAM)
        box(bm, C, (0, 6.1, FEED + .25), (.14, 2.4, .06), GOLD)
        for s in (-1, 1):                            # yoke mount: the arm that carries the cage and the power
            beam(bm, C, (s * .72, 2.6, ARM), (s * .9, WALL * SEC + .2, ARM), .62, STEEL)
        box(bm, C, (0, (2.7 + WALL * SEC) / 2, ARM), (.62, WALL * SEC - 2.7, 1.25), BURG)
        box(bm, C, (0, (3.4 + WALL * SEC) / 2, ARM - .66), (.30, WALL * SEC - 4.6, .06), GOLD)
        for r in (4.2, 7.4, 10.6):
            box(bm, C, (0, r, ARM), (2.45, .30, 1.45), BRASS)
        beam(bm, C, (0, 4.6, ARM - .6), (0, 3.4, top - .5), .30, CREAM)
    for k in range(8):                               # plinth: inspection hatches and warm vents
        F = face_rot(k)
        prism(bm, F @ T(0, 0, .69), chamfered(.75, .20, .07), 3.45, 3.62, BURG)
        for x in (-.4, 0, .4):
            box(bm, F, (x, 3.64, .69), (.22, .04, .24), LIGHT if k % 2 == 0 else BRASS)
        box(bm, F, (0, 4.51, .10), (2.6, .05, .06), GOLD)
    finish(bm, "DriveCore", root)

    bm = bmesh.new()                                 # light in the gaps; it widens and narrows like the columns' light
    for j in range(6):
        z = FOOT + j * (PACK + GAP) - TALL / 2
        lathe(bm, [(2.1, z), (2.34, z + .10), (2.34, z + GAP - .10), (2.1, z + GAP)], GOLD)
    glow = finish(bm, "Core_Glow", root)
    glow.location.z = TALL / 2
    glow.scale = (.90, .90, 1)
    rings = []
    for n, z in enumerate(RINGS):
        bm = bmesh.new()
        lathe(bm, [(3.32, -.20), (3.75, -.20), (3.95, -.08), (3.95, .08), (3.75, .20), (3.32, .20)], [STEEL, BRASS, BURG, BRASS, STEEL, SHADE], 16, closed=True)
        for k in range(8):
            F = corner_rot(k)
            box(bm, F, (0, 3.92, 0), (.62, .22, .46), CREAM)
            prism(bm, F, disc(.13, 8), 4.02, 4.08, GOLD)
            box(bm, F, (0, 3.36, 0), (.40, .16, .56), BRASS)                     # shoes on the tie rods
        rings.append(finish(bm, f"Core_Ring_{n + 1}", root, (0, 0, 0)))
        rings[-1].location.z = z
    bm = bmesh.new()                                 # dampers: collars parked over the packs that slide up over the light
    for j in range(-1, 5):                           # the lowest one waits inside the plinth
        z = FOOT + GAP + j * (PACK + GAP) + .60
        lathe(bm, [(2.84, z), (2.96, z), (2.96, z + .52), (2.84, z + .52)], [STEEL, CREAM, STEEL, SHADE], 8, closed=True)
        for k in range(0, 8, 2):
            box(bm, face_rot(k), (0, 2.99, z + .26), (.5, .06, .12), BRASS)
    for k in range(0, 8, 2):
        beam(bm, face_rot(k), (0, 2.99, FOOT + GAP + .5), (0, 2.99, top - .9), .07, STEEL)
    damper = finish(bm, "Core_Damper", root)
    return glow, rings, damper


# ---------------------------------------------------------------- the room
def room(root):
    bm = bmesh.new()
    face = WALL * TAN
    lathe(bm, [(WALL + .24, -.25), (WALL + .24, 0)], STEEL)
    for k in range(8):                               # floor plates in two courses, with a lit walkway line
        F = face_rot(k)
        for r0, r1, n, m in ((4.7, 7.9, 3, STEEL), (8.1, 11.9, 4, SHADE)):
            for i in range(n):
                u0, u1 = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
                flat(bm, F, [(u0 * r0 * TAN + .02, r0), (u1 * r0 * TAN - .02, r0), (u1 * r1 * TAN - .02, r1), (u0 * r1 * TAN + .02, r1)], 0, .014, m)
        box(bm, F, (0, 8.0, .012), (2 * 8 * TAN, .10, .024), BRASS)
        for i in range(-3, 4):
            box(bm, F, (i * .9, 4.82, .016), (.30, .06, .03), LIGHT)
    leaves = []
    for k in range(8):
        F, C = face_rot(k), corner_rot(k)
        hole = {0: (-.8, .8, 0, 2.3), 4: (-.8, .8, DECK2, DECK2 + 2.3)}.get(k)
        wall(bm, F, WALL, face + .1, 0, TALL, hole)
        for i in range(4):                           # wall lining: burgundy below, cream above, brass between
            x0, x1 = -face + .45 + i * (2 * face - .9) / 4, -face + .45 + (i + 1) * (2 * face - .9) / 4
            for z0, z1, m in ((.25, 1.25, BURG), (1.35, 3.0, CREAM), (4.75, 5.65, BURG), (5.75, 7.7, CREAM), (8.0, 10.4, BURG)):
                if k in (0, 4) and i in (1, 2) and hole[2] - .4 < z0 < hole[3]:
                    continue
                if k in (3, 5) and z0 < 4:
                    continue
                plate(bm, F, x0 + .05, x1 - .05, z0, z1, WALL, -.06, m, .05)
        if hole:                                     # narrow lining beside and over each door
            for s in (-1, 1):
                for z0, z1, m in ((hole[2] + .30, hole[2] + 1.25, BURG), (hole[2] + 1.35, hole[2] + (3.0 if k == 0 else 3.3), CREAM)):
                    plate(bm, F, *sorted((s * 1.08, s * (face / 2 - .28))), z0, z1, WALL, -.06, m, .05)
        for z in (3.15, 7.85, 10.55):
            box(bm, F, (0, WALL - .07, z), (2 * face - .4, .14, .10), BRASS)
        for z in (3.05, 7.75):
            box(bm, F, (0, WALL - .10, z), (2 * face - 1.6, .08, .05), LIGHT)
        rad = WALL * SEC
        prism(bm, C @ T(0, 0, TALL / 2), chamfered(.42, TALL / 2, .04), rad - .55, rad + .2, CREAM)
        for s in (-1, 1):
            box(bm, C, (s * .30, rad - .58, TALL / 2), (.08, .08, TALL - .4), BRASS)
        for z, h in ((FEED, 1.3), (ARM, 2.1)):       # sockets where feeds and arms go through to the cage
            prism(bm, C @ T(0, 0, z), chamfered(1.25 if h > 2 else .75, h / 2, .2), rad - .85, rad - .5, BRASS if h < 2 else STEEL)
        beam(bm, C, (.0, rad - .75, FEED + .6), (0, rad - .75, ARM - 1.0), .24, BRASS)          # bus bar between the two
        for z in (5.0, 6.2, 7.3):
            box(bm, C, (0, rad - .72, z), (.42, .30, .12), CREAM)
        beam(bm, C, (0, rad - .3, TALL - .3), (0, 4.0, TALL - .3), .40, CREAM)                   # ceiling beams
        for r in (6.0, 8.6, 11.0):
            box(bm, F, (0, r, TALL - .10), (2 * r * TAN - .7, .9, .12), BURG)
        box(bm, F, (0, 7.3, TALL - .16), (4.6, .26, .10), LIGHT)
        box(bm, F, (0, 9.8, TALL - .16), (6.2, .26, .10), LIGHT)
    lathe(bm, [(WALL + .24, TALL), (WALL + .24, TALL + .2)], STEEL)
    lathe(bm, [(7.0, 10.10), (7.24, 10.10), (7.24, 10.34), (7.0, 10.34)], STEEL, 8, closed=True)                                # crane ring
    # gallery: a full ring with stair wells on the port and starboard faces
    T0, T1 = INNER * TAN, WALL * TAN
    for k in range(8):
        F = face_rot(k)
        if k in (2, 6):
            q = 10.25
            flat(bm, F, [(-T0, INNER), (T0, INNER), (q * TAN, q), (-q * TAN, q)], DECK2 - .22, DECK2, STEEL, SHADE)
            flat(bm, F, [(-q * TAN, q), (-1.5, q), (-1.5, WALL), (-T1, WALL)], DECK2 - .22, DECK2, STEEL, SHADE)
            flat(bm, F, [(2.75, q), (q * TAN, q), (T1, WALL), (2.75, WALL)], DECK2 - .22, DECK2, STEEL, SHADE)
            hull(f"Collision_Gallery_{k + 1}", root, [F @ Vector((x, y, z)) for x, y in ((-T0, INNER), (T0, INNER), (q * TAN, q), (-q * TAN, q)) for z in (DECK2 - .22, DECK2)])
            hull(f"Collision_Gallery_{k + 1}_A", root, [F @ Vector((x, y, z)) for x, y in ((-q * TAN, q), (-1.5, q), (-1.5, WALL), (-T1, WALL)) for z in (DECK2 - .22, DECK2)])
            hull(f"Collision_Gallery_{k + 1}_B", root, [F @ Vector((x, y, z)) for x, y in ((2.75, q), (q * TAN, q), (T1, WALL), (2.75, WALL)) for z in (DECK2 - .22, DECK2)])
            rail(bm, [F @ Vector(p) for p in ((2.75, q, DECK2), (-1.5, q, DECK2), (-1.5, WALL - .1, DECK2))], root, f"Well_{k}")
        else:
            flat(bm, F, [(-T0, INNER), (T0, INNER), (T1, WALL), (-T1, WALL)], DECK2 - .22, DECK2, STEEL, SHADE)
            hull(f"Collision_Gallery_{k + 1}", root, [F @ Vector((x, y, z)) for x, y in ((-T0, INNER), (T0, INNER), (T1, WALL), (-T1, WALL)) for z in (DECK2 - .22, DECK2)])
        box(bm, F, (0, INNER - .04, DECK2 - .16), (2 * T0, .10, .40), BRASS)
        box(bm, F, (0, INNER + .5, DECK2 - .26), (4.2, .18, .06), LIGHT)
        for x in (-1.9, 1.9):                        # brackets under the gallery
            beam(bm, F, (x, INNER + .15, DECK2 - .25), (x, WALL, DECK2 - 1.5), .18, CREAM)
        e = [(-T0, INNER + .06, DECK2), (T0, INNER + .06, DECK2)]
        if k == 0:                                   # open to the pulpit
            rail(bm, [F @ Vector(p) for p in (e[0], (-1.6, INNER + .06, DECK2))], root, "0a")
            rail(bm, [F @ Vector(p) for p in ((1.6, INNER + .06, DECK2), e[1])], root, "0b")
        else:
            rail(bm, [F @ Vector(p) for p in e], root, f"{k}")
    # the pulpit: control station on a spur of the gallery, right in front of the core
    F = face_rot(0)
    flat(bm, F, [(-1.6, 5.75), (1.6, 5.75), (1.6, INNER), (-1.6, INNER)], DECK2 - .22, DECK2, STEEL, SHADE)
    hull("Collision_Pulpit", root, corners(-1.6, 1.6, 5.75, INNER, DECK2 - .22, DECK2, F))
    for x in (-1.3, 1.3):
        beam(bm, F, (x, 6.1, DECK2 - .25), (x, 9.4, 2.4), .22, CREAM)
        beam(bm, F, (x, 9.4, 2.4), (x, WALL, 2.4), .22, CREAM)
    rail(bm, [F @ Vector(p) for p in ((-1.55, INNER, DECK2), (-1.55, 5.8, DECK2), (1.55, 5.8, DECK2), (1.55, INNER, DECK2))], root, "Pulpit")
    W = F @ T(0, 7.25, DECK2)
    desk(bm, W, 2.6, 3)
    hull("Collision_Desk_Pulpit", root, corners(-1.3, 1.3, -1.16, -.38, 0, 1.34, W))
    empty("Stand_01", root, .5, W.translation, forward=F.to_3x3() @ Vector((0, -1, 0)))
    empty("Interact_01", root, .4, W @ Vector((0, -.6, 1.1)), forward=F.to_3x3() @ Vector((0, 1, 0)))
    # stairs, port and starboard
    for k in (2, 6):
        F = face_rot(k)
        n, x0, run = 22, -3.35, .275
        for i in range(n):
            z = DECK2 * (i + 1) / n
            box(bm, F, (x0 + (i + .5) * run, 10.90, z - .03), (run + .03, 1.05, .06), SHADE)
            box(bm, F, (x0 + i * run + .02, 10.90, z - .02), (.05, 1.05, .07), BRASS)
        x1 = x0 + n * run
        for y in (10.33, 11.47):
            beam(bm, F, (x0 - .05, y, .05), (x1, y, DECK2 - .12), .16, BURG)
            for z, w in ((1.0, .055), (.55, .035)):
                beam(bm, F, (x0, y, z + .1), (x1 - (.9 if y < 11 else 0), y, z + DECK2 * (1 - (.9 / (n * run) if y < 11 else 0))), w, BRASS)
            for i in range(0, n - 2, 4):
                beam(bm, F, (x0 + (i + .5) * run, y, DECK2 * (i + 1) / n), (x0 + (i + .5) * run, y, DECK2 * (i + 1) / n + 1.0), .045, BRASS)
        hull(f"Collision_Stair_{'Port' if k == 2 else 'Stbd'}", root, [F @ Vector(p) for y in (10.38, 11.42) for p in ((x0 - .1, y, 0), (x1, y, DECK2), (x1, y, DECK2 - .4), (x0 + .5, y, 0))])
        for i, m in enumerate((BURG, CREAM, BURG)):  # tool lockers in the space under the stair
            x = 1.15 + i * .75
            box(bm, F, (x, 10.95, .95 + i * .22), (.70, .90, 1.9 + i * .44), m)
            box(bm, F, (x - .2, 10.48, 1.1), (.05, .06, .4), BRASS)
        hull(f"Collision_StairLockers_{k}", root, corners(.8, 3.0, 10.5, 11.4, 0, 2.2, F))
    # forward port face: workbench and tool wall
    F = face_rot(1)
    box(bm, F, (0, 11.35, .98), (6.0, 1.0, .10), BRASS)
    box(bm, F, (0, 11.35, 1.035), (5.9, .92, .012), SHADE)
    for x in (-2.7, -.9, .9, 2.7):
        box(bm, F, (x, 11.40, .48), (.9, .85, .92), BURG if x < 0 else CREAM)
        for z in (.25, .55, .80):
            box(bm, F, (x, 10.95, z), (.5, .05, .05), BRASS)
    box(bm, F, (0, 11.88, 2.05), (6.0, .10, 1.4), SHADE)
    for i in range(15):                              # tools hung by size, wrenches, probes and drivers
        x, L = -2.7 + i * .385, .35 + .28 * ((i * 7) % 4) / 3
        beam(bm, F, (x, 11.80, 2.60), (x, 11.80, 2.60 - L), .05, (STEEL, BRASS, CREAM)[i % 3])
        box(bm, F, (x, 11.79, 2.60 - L), (.14, .06, .10), (BRASS, STEEL, BURG)[i % 3])
        if i % 2:
            box(bm, F, (x, 11.80, 1.62), (.22, .10, .16), (CREAM, BURG, BRASS)[i % 3])
    lathe(bm, [(.30, 0), (.30, .12), (.14, .16), (.14, .36), (.24, .40), (.24, .50)], [STEEL, BRASS, SHADE, BRASS, CREAM], 12, F @ T(-1.6, 11.25, 1.04))     # a pump rotor being rebuilt
    box(bm, F, (1.7, 11.35, 1.22), (.9, .5, .36), STEEL)
    box(bm, F, (1.7, 11.08, 1.24), (.7, .04, .20), GOLD)
    beam(bm, F, (.4, 11.7, 1.04), (.4, 11.5, 1.85), .06, BRASS)                  # bench lamp
    box(bm, F, (.4, 11.3, 1.88), (.5, .22, .06), LIGHT)
    hull("Collision_Workbench", root, corners(-3.0, 3.0, 10.85, 12, 0, 1.05, F))
    empty("Interact_03", root, .4, F @ Vector((0, 10.8, 1.0)), forward=F.to_3x3() @ Vector((0, -1, 0)))
    # forward starboard face: spare parts, with a whole spare coil pack on its cradle
    F = face_rot(7)
    lathe(bm, [(.55, -.5), (.95, -.5), (1.10, -.45), (1.10, -.32), (.95, -.28), (.95, .02), (1.10, .06), (1.10, .20), (.95, .25), (.55, .25)],
          [CREAM, BRASS, BRASS, SHADE, BURG, SHADE, BRASS, BRASS, CREAM], 8, F @ T(-1.9, 10.6, 1.45) @ R(90, "X"))
    for s in (-1, 1):
        beam(bm, F, (-1.9 + s * 1.0, 10.45, .05), (-1.9 + s * .45, 10.45, .62), .16, STEEL)
    box(bm, F, (-1.9, 10.5, .08), (2.5, 1.2, .16), STEEL)
    for x in (.55, 3.35):
        for y in (11.0, 11.85):
            box(bm, F, (x, y, 1.45), (.10, .10, 2.9), CREAM)
    for z in (.30, 1.10, 1.90, 2.70):
        box(bm, F, (1.95, 11.42, z), (2.9, .95, .07), STEEL)
    for i in range(9):
        x, z = .95 + (i % 3) * .95, .34 + .8 * (i // 3)
        if i % 4 == 3:
            lathe(bm, [(.10, 0), (.30, 0), (.30, .5), (.10, .5)], BRASS, 10, F @ T(x, 11.4, z), closed=True)
        else:
            box(bm, F, (x, 11.4, z + .25), (.72, .7, .48), (BURG, CREAM, SHADE)[i % 3])
            box(bm, F, (x, 11.03, z + .25), (.3, .05, .12), BRASS)
    hull("Collision_Spares", root, corners(.5, 3.4, 10.95, 12, 0, 2.8, F))
    hull("Collision_SpareCoil", root, corners(-3.1, -.7, 9.9, 11.2, 0, 2.6, F))
    # aft quarters: coolant leaves the plinth, passes a pump and climbs a finned exchanger to the hull radiators overhead
    louvres, rotors = [], []
    for k in (3, 5):
        F = face_rot(k)
        for s, m in ((-1, CREAM), (1, BURG)):
            pipe(bm, [F @ Vector(p) for p in ((s * 1.2, 4.2, .34), (s * 1.2, 7.3, .34))], .20, m)
            pipe(bm, [F @ Vector(p) for p in ((s * 1.2, 8.7, .34), (s * 1.2, 10.7, .34), (s * 1.2, 10.7, 1.0))], .20, m)
            lathe(bm, [(.62, 0), (.62, .12), (.52, .2), (.52, 1.0), (.62, 1.08), (.40, 1.2)], [STEEL, BRASS, m, BRASS, BRASS], 12, F @ T(s * 1.2, 8.0, 0))
            c = bmesh.new()
            lathe(c, [(.10, 0), (.10, .26)], STEEL, 8)
            for q in range(4):
                box(c, R(45 * q, "Z"), (0, 0, .10), (.70, .10, .10), BRASS)
            r = finish(c, f"PumpRotor_{len(rotors) + 1}", root, (0, 0, 0))
            r.matrix_basis = F @ T(s * 1.2, 8.0, 1.2)
            rotors.append(r)
            hull(f"Collision_Pump_{len(rotors)}", root, [F @ (Vector((s * 1.2, 8.0, 0)) + p) for p in corners(-.62, .62, -.62, .62, 0, 1.45)])
            pipe(bm, [F @ Vector(p) for p in ((s * 3.0, 11.3, 3.2), (s * 3.0, 11.3, TALL - .4))], .24, m)          # up to the radiators
        box(bm, F, (0, 6.1, .60), (3.4, 1.3, .06), STEEL)
        for y in (5.4, 6.8):
            box(bm, F, (0, y, .30), (3.4, .20, .10), BRASS)
        box(bm, F, (0, 11.45, .55), (7.2, .9, 1.1), STEEL)
        box(bm, F, (0, 11.45, 3.25), (7.4, 1.0, .35), BURG)
        for i in range(19):
            box(bm, F, (-3.4 + i * .378, 11.45, 2.1), (.09, .80, 2.0), CREAM if i % 3 else BRASS)
        for i in range(5):
            box(bm, F, (0, 11.55, 1.3 + i * .4), (6.9, .12, .12), GOLD if i in (1, 3) else STEEL)
        for i in range(3):
            c = bmesh.new()
            for j in range(4):
                box(c, I, (0, 0, -.6 + j * .4), (2.2, .05, .34), BURG if j % 2 else BRASS)
            for x in (-1.12, 1.12):
                box(c, I, (x, 0, 0), (.06, .08, 1.7), STEEL)
            lv = finish(c, f"HeatLouvre_{len(louvres) + 1}", root)
            lv.matrix_basis = F @ T(-2.32 + i * 2.32, 10.92, 2.95) @ T(0, 0, -.85)
            louvres.append(lv)
        hull(f"Collision_Exchanger_{k}", root, corners(-3.7, 3.7, 10.85, 12, 0, 3.4, F))
        for s in (-1, 1):
            hull(f"Collision_Coolant_{k}_{'A' if s < 0 else 'B'}", root, corners(*sorted((s * .95, s * 1.45)), 4.4, 10.85, 0, .60, F))
    # aft face, lower level: the column board, one tall gauge for each coil column
    F = face_rot(4)
    box(bm, F, (0, 11.80, 1.75), (7.6, .30, 2.9), SHADE)
    box(bm, F, (0, 11.62, 3.12), (7.8, .20, .14), BRASS)
    box(bm, F, (0, 11.62, .38), (7.8, .20, .14), BRASS)
    for i in range(8):
        x = -3.2 + i * .914
        box(bm, F, (x, 11.62, 1.85), (.58, .08, 2.0), BRASS)
        box(bm, F, (x, 11.57, 1.85), (.46, .06, 1.86), STEEL)
        for j in range(7):
            box(bm, F, (x, 11.53, 1.10 + j * .25), (.36, .05, .14), GOLD if j < 5 + (i * 3) % 3 else BRASS)
        prism(bm, F @ T(x, 0, .72), disc(.12, 12), 11.55, 11.62, CREAM)
    hull("Collision_ColumnBoard", root, corners(-3.9, 3.9, 11.5, 12, 0, 3.2, F))
    empty("Interact_04", root, .4, F @ Vector((0, 11.4, 1.4)), forward=F.to_3x3() @ Vector((0, -1, 0)))
    W = F @ T(0, 9.9, 0) @ R(180, "Z")
    desk(bm, W, 1.8, 7)
    hull("Collision_Desk_Lower", root, corners(-.9, .9, -1.16, -.38, 0, 1.34, W))
    empty("Stand_02", root, .5, W.translation, forward=W.to_3x3() @ Vector((0, -1, 0)))
    # the hand brake: a wheel on the gallery whose shaft drives the dampers with no power at all
    F = face_rot(4)
    box(bm, F, (0, INNER + .16, DECK2 + .75), (.50, .34, 1.5), BURG)
    box(bm, F, (0, INNER + .16, DECK2 + 1.55), (.60, .44, .12), BRASS)
    beam(bm, F, (0, INNER - .22, 2.45), (0, INNER - .22, DECK2 + 1.2), .14, STEEL)       # down past the gallery edge, then in to the core below the rings
    beam(bm, F, (0, INNER - .22, DECK2 + 1.2), (0, INNER + .3, DECK2 + 1.2), .14, STEEL)
    beam(bm, F, (0, 2.9, 2.45), (0, INNER - .1, 2.45), .14, STEEL)
    for r in (4.6, 6.6, 8.48):
        box(bm, F, (0, r, 2.45), (.28, .28, .28), BRASS)
    for z in (DECK2 + 1.2, DECK2 - .1):
        box(bm, F, (0, INNER - .22, z), (.30, .30, .30), BRASS)
    box(bm, F, (0, 3.06, 2.45), (.60, .22, .60), CREAM)
    box(bm, F, (0, INNER + .60, DECK2 + .012), (1.6, .9, .024), BRASS)
    hull("Collision_HandBrake", root, corners(-.45, .45, INNER, INNER + .62, DECK2, DECK2 + 1.75, F))
    leaves += doorway(bm, face_rot(0), WALL, 0, root, 1)
    leaves += doorway(bm, face_rot(4), WALL, DECK2, root, 2)
    # hoist on the crane ring, over the workbench side
    M = R(-160, "Z")
    box(bm, M, (0, 7.12, 9.95), (.8, .7, .34), BRASS)
    box(bm, M, (0, 7.12, 9.62), (.55, .5, .36), STEEL)
    beam(bm, M, (0, 7.12, 9.5), (0, 7.12, 7.4), .05, STEEL)
    box(bm, M, (0, 7.12, 7.3), (.30, .22, .30), BURG)
    finish(bm, "EngineRoom", root)
    bm = bmesh.new()
    lathe(bm, [(.44, -.035), (.52, -.035), (.52, .035), (.44, .035)], BRASS, 20, R(-90, "X"), closed=True)
    for q in range(4):
        box(bm, R(45 * q, "Y"), (0, 0, 0), (.92, .04, .06), RED if q == 0 else BRASS)
    lathe(bm, [(.10, -.06), (.10, .06)], STEEL, 12, R(-90, "X"))
    wheel = finish(bm, "HandBrake_Wheel", root)
    wheel.matrix_basis = F @ T(0, INNER + .42, DECK2 + 1.2)
    empty("Interact_02", root, .4, F @ Vector((0, INNER + .55, DECK2 + 1.2)), forward=F.to_3x3() @ Vector((0, 1, 0)))
    empty("Stand_03", root, .5, F @ Vector((0, INNER + 1.12, DECK2)), forward=F.to_3x3() @ Vector((0, -1, 0)))
    beacons = []
    for k in range(0, 8, 2):                         # warning lamps: dark until the breach clip switches them on
        C = corner_rot(k)
        c = bmesh.new()
        lathe(c, [(.24, 0), (.24, .10), (.10, .10), (.10, .30), (.24, .30), (.20, .38)], [STEEL, BRASS, SHADE, BRASS, BRASS], 10)
        ob = finish(c, f"WarningLamp_{len(beacons) + 1}", root)
        ob.matrix_basis = C @ T(0, WALL * SEC - .78, 7.95)
        c = bmesh.new()
        lathe(c, [(.27, -.13), (.27, .13)], RED, 10)
        for q in (0, 180):
            box(c, R(q, "Z"), (0, .40, 0), (.12, .30, .16), RED)
        b = finish(c, f"WarningLight_{len(beacons) + 1}", ob, (0, 0, 0))
        b.location, b.scale = (0, 0, .20), (.01, .01, .01)
        beacons.append(b)
    bands_ = []
    for n, (r, z) in enumerate(((INNER - .16, DECK2 - .16), (INNER - .16, DECK2 + .02), (3.56, 9.99))):          # red lines of light on the gallery edge and the core's collar
        c = bmesh.new()
        lathe(c, [(r - .03, -.045), (r, -.045), (r, .045), (r - .03, .045)], RED, 8, closed=True)
        b = finish(c, f"WarningBand_{n + 1}", root)
        b.location.z = z
        b.scale = (1.012, 1.012, .01) if n < 2 else (.97, .97, .01)              # switched off it lies inside the trim
        bands_.append(b)
    return leaves, louvres, rotors, wheel, beacons, bands_


def main():
    scene = setup(31)
    root = empty("CompoundInterest_EngineRoom", None, 3)
    glow, rings, damper = core(root)
    leaves, louvres, rotors, wheel, beacons, bands_ = room(root)
    hull("Collision_Core", root, octa(4.5, 0, 4.5, .45))
    hull("Collision_CoreColumn", root, octa(4.05, .45, 4.05, TALL))
    hull("Collision_Floor", root, octa(WALL + .24, -.25, WALL + .24, 0))
    hull("Collision_Ceiling", root, octa(WALL + .24, TALL, WALL + .24, TALL + .2))
    for k in range(8):
        F, h = face_rot(k), WALL * TAN + .1
        hole = {0: (0, 2.3), 4: (DECK2, DECK2 + 2.3)}.get(k)
        parts = [(-h, h, 0, TALL)] if not hole else [(-h, -.8, 0, TALL), (.8, h, 0, TALL), (-.8, .8, hole[1], TALL)] + ([(-.8, .8, 0, hole[0])] if hole[0] else [])
        for i, (a, b, c, d) in enumerate(parts):
            hull(f"Collision_Wall_{k + 1}_{i + 1}", root, corners(a, b, WALL - .06, WALL + .24, c, d, F))
        hull(f"Collision_Pillar_{k + 1}", root, corners(-.42, .42, WALL * SEC - .75, WALL * SEC + .2, 0, TALL, corner_rot(k)))
    group = [root, *root.children_recursive]
    unwrap(group)

    # ---- clips. Every core clip moves the same parts, so any of them can follow any other.
    scene.frame_start, scene.frame_end = 1, 241
    END = 241
    g = lambda s: (s, s, 1)
    wave = [(f, None, None, g(.90 + .05 * math.sin(2 * math.pi * (f - 1) / 240 * 2))) for f in range(1, END + 1, 15)]
    move_clip("Core_Idle", glow, wave, "BEZIER")
    for i, r in enumerate(rings):
        s = 1 if i else -1
        move_clip("Core_Idle", r, [(f, (0, 0, .28 * s * math.sin(2 * math.pi * (f - 1) / 240)), s * 45 * (f - 1) / 240) for f in range(1, END + 1, 15)], "LINEAR")
    for r in rotors:
        move_clip("Core_Idle", r, [(1, None, 0), (END, None, 45 * 12)], "LINEAR")
    # charge: the rings close on the middle while the light gathers, then opens out
    move_clip("Core_Charge", glow, [(1, None, None, g(.90)), (45, None, None, g(.70)), (100, None, None, g(1.0)), (120, None, None, g(1.22)), (150, None, None, g(1.24))])
    mid = sum(RINGS) / 2
    for i, r in enumerate(rings):
        s = 1 if i else -1
        near = mid + s * .42 - RINGS[i]
        move_clip("Core_Charge", r, [(1, (0, 0, 0), 0), (45, (0, 0, (.55, .15)[i]), s * 45), (110, (0, 0, near), s * 270), (150, (0, 0, near), s * 450)])
    for r in rotors:
        move_clip("Core_Charge", r, [(1, None, 0), (150, None, 45 * 26)], "LINEAR")
    # shutdown: the wheel is turned, the dampers slide over the light, the rings sink onto the feeds
    move_clip("Core_Shutdown", wheel, [(1, None, 0), (90, None, 720)], axis=1)
    move_clip("Core_Shutdown", damper, [(1, (0, 0, 0), None), (15, (0, 0, 0), None), (95, (0, 0, .55), None), (150, (0, 0, .55), None)])
    move_clip("Core_Shutdown", glow, [(1, None, None, g(.90)), (20, None, None, g(.90)), (110, None, None, g(.55)), (150, None, None, g(.55))])
    for i, r in enumerate(rings):
        move_clip("Core_Shutdown", r, [(1, (0, 0, 0), 0), (20, (0, 0, 0), 0), (150, (0, 0, (4.02, 4.66)[i] - RINGS[i]), 45)])
    for r in rotors:
        move_clip("Core_Shutdown", r, [(1, None, 0), (150, None, 45 * 6)])
    # breach warning, a 4 s loop: lamps flash and turn, the light flutters, the rings shake, the heat louvres stand open
    flutter = [.90, 1.12, .80, 1.18, .95, 1.06, .74, 1.15, .90]
    move_clip("Core_Breach_Warning", glow, [(1 + i * 15, None, None, g(v)) for i, v in enumerate(flutter)], "LINEAR")
    for i, r in enumerate(rings):
        shake = [0, .10, -.08, .12, -.10, .07, -.12, .09, 0]
        move_clip("Core_Breach_Warning", r, [(1 + j * 15, (0, 0, v * (1 if i else -1)), [0, 1.5, -1.5, 2, -1, 1.5, -2, 1, 0][j]) for j, v in enumerate(shake)], "LINEAR")
    for b in beacons:
        keys = []
        for j in range(5):
            f = 1 + j * 30
            keys += [(f, None, 180 * j, (.01,) * 3)] + ([(f + 6, None, 180 * j + 36, (1,) * 3), (f + 18, None, 180 * j + 108, (1,) * 3), (f + 24, None, 180 * j + 144, (.01,) * 3)] if j < 4 else [])
        move_clip("Core_Breach_Warning", b, [(f, None, t, s) for f, _, t, s in keys], "LINEAR")
    for b in bands_:
        off = tuple(b.scale)
        move_clip("Core_Breach_Warning", b, [(f, None, None, (1, 1, 1) if on else off) for j in range(4) for f, on in ((1 + j * 30, 0), (7 + j * 30, 1), (19 + j * 30, 1), (25 + j * 30, 0))] + [(121, None, None, off)], "LINEAR")
    for lv in louvres:
        lv.rotation_euler = lv.matrix_basis.to_euler()
        move_clip("Core_Breach_Warning", lv, [(1, (0, 0, .0), None), (12, (0, 0, .30), None), (109, (0, 0, .30), None), (121, (0, 0, 0), None)])
    for r in rotors:
        move_clip("Core_Breach_Warning", r, [(1, None, 0), (121, None, 45 * 20)], "LINEAR")
    for n in (1, 2):
        for ob, d in leaves[2 * n - 2:2 * n]:
            move_clip(f"Door_{n:02d}_Open", ob, [(1, (0, 0, 0), None), (30, tuple(d), None)])
    export("compound_interest_engine_room.glb", group)
    pts = [o.matrix_world @ v.co for o in solids(group) for v in o.data.vertices]
    print("BUILD OK triangles", count(group), "materials", len({m.name for o in solids(group) for m in o.data.materials}), "size",
          [round(max(p[i] for p in pts) - min(p[i] for p in pts), 2) for i in range(3)], "ship z", round(min(p.z for p in pts) + FLOOR_Z, 2), round(max(p.z for p in pts) + FLOOR_Z, 2))
    far = min(min((plan(p.z + FLOOR_Z)[k] - Vector((p.x, p.y, 0))).dot(n) for k in range(8)
                  for n in [Vector(((plan(p.z + FLOOR_Z)[(k + 1) % 8] - plan(p.z + FLOOR_Z)[k]).y, -(plan(p.z + FLOOR_Z)[(k + 1) % 8] - plan(p.z + FLOOR_Z)[k]).x, 0)).normalized()]) for p in pts[::7])
    print("CHECK smallest distance to the hull skin", round(far, 2), "m")
    parts = solids(group)
    for clip, movers, frames in (("Core_Idle", [glow, *rings, *rotors], (1, 60, 120, 180)), ("Core_Charge", [glow, *rings], (1, 45, 80, 110, 150)), ("Core_Shutdown", [wheel, damper, *rings], (1, 50, 95, 150)),
                                 ("Core_Breach_Warning", [*beacons, *louvres, *rings], (1, 10, 40, 100)), ("Door_01_Open", [o for o, _ in leaves[:2]], (1, 15, 30)), ("Door_02_Open", [o for o, _ in leaves[2:]], (1, 15, 30))):
        hits = {}
        for f in frames:
            pose(group, **{clip: f})
            trees = {o.name: tree(o) for o in parts}
            for m in movers:
                for n, t in trees.items():
                    if n != m.name and trees[m.name].overlap(t):
                        hits.setdefault(tuple(sorted((m.name, n))), set()).add(f)
        print("CHECK", clip, "movers:", hits or "clear")
    pose(group)
    if CHECK:
        return

    # ---- presentation
    import build_character
    studio(.0)
    for k in range(8):
        lamp("AREA", face_rot(k) @ Vector((0, 8.6, TALL - .4)), 330, size=4.5, size_y=1.2)
        lamp("AREA", face_rot(k) @ Vector((0, 10.2, DECK2 - .35)), 170, color=(1, .86, .68), size=4.0, size_y=.8)
    for z in (2.2, 5.6, 8.6):
        for k in range(0, 8, 2):
            lamp("POINT", corner_rot(k) @ Vector((0, 4.6, z)), 60, color=(1, .62, .18), size=.6)
    lamp("AREA", face_rot(1) @ Vector((0, 9.6, 3.4)), 120, color=(1, .88, .72), size=5, size_y=.6)
    lamp("AREA", face_rot(7) @ Vector((0, 9.6, 3.4)), 120, color=(1, .88, .72), size=5, size_y=.6)
    crew = []

    def person(M, turns, drop=(0, 0, 0)):
        arm, pieces, socks, _ = build_character.make()
        arm.matrix_world = M
        ombrey.set_pose(arm, turns, drop)
        crew.append((arm, pieces))
    at = lambda n: next(o for o in group if o.name == n).matrix_world.copy()
    work = ombrey.stand(0, 4)
    work.update({f"upper_arm_{a}": [(ombrey.Y, 14 * q), (ombrey.X, -24)] for a, q in (("L", 1), ("R", -1))})
    work.update({f"forearm_{a}": [(ombrey.X, -52)] for a in "LR"})
    work.update({"hand_L": [(ombrey.ROLL_L, 75)], "hand_R": [(ombrey.ROLL_R, -75)], "head": [(ombrey.X, 10)]})
    person(at("Stand_01"), work)
    person(at("Stand_03"), work)
    person(at("Stand_02"), {**ombrey.stand(0, -10), "head": [(ombrey.X, -8)]})
    F = face_rot(1)
    person(F @ T(-.9, 10.35, 0) @ R(180, "Z"), work)
    F = face_rot(7)
    person(F @ T(1.2, 9.6, DECK2) @ R(20, "Z"), {**ombrey.stand(0, 12), "head": [(ombrey.X, 8)]})
    if not DRAFT:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "compound_interest_engine_room.blend"))
    for name, loc, target, lens, clips in (
            ("62_engine_room", (8.35, -7.6, 6.75), (-.6, .3, 4.25), 15, dict(Core_Idle=60)),
            ("63_engine_core", (4.6, -6.9, 6.25), (-.75, 0, 5.7), 15, dict(Core_Charge=132)),
            ("draft_engine_floor", (-6.8, -7.2, 1.75), (3, 3, 2.6), 18, dict(Core_Idle=60)), ("draft_engine_aft", (-8.8, -2.0, 6.4), (3, 9, 3.6), 18, dict(Core_Shutdown=150)),
            ("draft_engine_breach", (9.2, 4.4, 6.4), (-3, -3, 5), 18, dict(Core_Breach_Warning=15)), ("draft_engine_tools", (3.0, -4.6, 1.8), (8.2, -9.2, 1.4), 22, {})):
        if ONLY and name not in ONLY or not ONLY and name.startswith("draft"):
            continue
        pose(group, **clips)
        aim(loc, target, lens)
        shoot(name)


if __name__ == "__main__":
    main()
