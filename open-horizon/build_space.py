"""Builds the things the Marowen leave between the stars, each its own .glb in space/:
  derelict      the First Light, a 64 m two-float explorer lost generations ago; one way in, at Entry_01
  beacon        an 18 m harbor buoy that marks safe routes (Beacon_Pulse, Interact_01)
  satellite_a   surveyor: a long shaded telescope that maps coasts and weather
  satellite_b   relay: a wide ribbed dish that keeps the islands in touch

Run:  blender --background --factory-startup --python-exit-code 1 --python build_space.py [-- derelict|beacon|satellites, options]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wreckage import *  # noqa: F403

ONLY = [k for k in ("derelict", "beacon", "satellites") if k in OPT] or ["derelict", "beacon", "satellites"]


def start():
    reset()
    prepare()


def tidy(top):
    for ob in top.children_recursive:
        if ob.type == "MESH" and not is_helper(ob):
            slim(ob)


def size(top):
    p = [o.matrix_world @ v.co for o in top.children_recursive if o.type == "MESH" and not is_helper(o) for v in o.data.vertices]
    return [round(max(q[i] for q in p) - min(q[i] for q in p), 1) for i in range(3)]


# ---------------------------------------------------------------- the derelict
def derelict():
    start()
    root = empty("Derelict")
    W = curve([(-34, .5), (-29, 1.7), (-20, 3.0), (-6, 4.0), (10, 4.3), (24, 3.9), (30, 3.4)])
    U = curve([(-34, .4), (-29, 1.3), (-20, 2.8), (-6, 3.9), (10, 4.0), (24, 3.6), (30, 3.3)])
    L = curve([(-34, .4), (-29, 1.1), (-20, 2.2), (-6, 3.3), (10, 3.6), (24, 3.3), (30, 3.0)])

    def surface(y, deg):
        """Rounded hull section; 0 degrees is the crown, 90 is port."""
        a = rad(deg)
        s, c = math.sin(a), math.cos(a)
        f = lambda v, k: math.copysign(abs(v) ** k, v)
        p = Vector((W(y) * f(s, .80), y, (U(y) if c > 0 else L(y)) * f(c, .80)))
        n = Vector((s / W(y), 0, c / (U(y) if c > 0 else L(y)))).normalized()
        return p, n
    rng = random.Random(12)
    bm = bmesh.new()
    ys = [-34 + 64 * i / 40 for i in range(41)]
    tone = {}
    loft(bm, [[surface(y, 360 * k / 32)[0] for k in range(32)] for y in ys],
         lambda i, k: DARK if i is None else tone.setdefault((i // 4, k // 4), TAN if k // 4 in (3, 4) else rng.choice((WHITE, WHITE, WHITE, WHITE, WHITE, TAN, SHELL))))
    hull = loose(bm, "DerelictHull")
    wounds = [(Vector((-3.2, -8, 1.6)), (2.6, 4.2, 2.6), (-1, 0, .5), 1), (Vector((1.5, 17, 3.4)), (2.6, 3.4, 2.2), (.3, 0, 1), 2), (Vector((2.6, -23, -1.2)), (1.5, 2.2, 1.5), (1, 0, -.4), 3)]
    pieces = []
    raw = copy(hull)
    for at, sz, n, seed in wounds:
        cut = blast(at, sz, seed + 20)
        boolean(hull, cut)
        pieces.append(fill(raw, cut, (-4.5, 4.5, at.y - sz[1] * 1.4, at.y + sz[1] * 1.4, -3.6, 4.2), seed + 40, -1.1, .95))
        pieces.append(shards([hull], at, n, min(sz) * 1.0, 6, seed + 9))
        drop(cut)
    drop(raw)

    # the way in: a cargo lock on the port side, its outer door jammed halfway
    EY, F, R_ = 4.0, -1.1, 1.5                                       # lock centre along the hull, floor height, half width
    x0, x1 = -.6, W(EY) + .6
    room = bmesh.new()
    block(room, x0, x1, EY - R_, EY + R_, F, F + 2.45, TAN)
    room = loose(room, "Room")
    boolean(hull, room)
    drop(room)
    bm = bmesh.new()
    for s in (-1, 1):                                                # door frame, floor ribs, lockers, dead panels
        block(bm, W(EY) - .55, W(EY) + .16, EY + s * R_, EY + s * (R_ + .22), F - .15, F + 2.6, GOLD)
        block(bm, x0, W(EY) - .5, EY + s * (R_ - .05), EY + s * (R_ + .02), F, F + 2.45, WHITE)
    block(bm, W(EY) - .55, W(EY) + .16, EY - R_ - .22, EY + R_ + .22, F + 2.42, F + 2.64, GOLD)
    block(bm, W(EY) - .55, W(EY) + .20, EY - R_ - .22, EY + R_ + .22, F - .22, F + .01, GOLD)
    block(bm, x0, W(EY) - .3, EY - R_, EY + R_, F - .05, F + .02, SHELL)
    for i in range(9):
        block(bm, x0 + .3 + i * .48, x0 + .42 + i * .48, EY - R_ + .1, EY + R_ - .1, F, F + .05, DARK)
    for i in range(3):
        block(bm, .1 + i * .8, .78 + i * .8, EY + R_ - .50, EY + R_, F + .02, F + 2.0, TAN if i != 1 else BURNT[0])
        block(bm, .2 + i * .8, .68 + i * .8, EY + R_ - .54, EY + R_ - .49, F + 1.2, F + 1.8, SHELL)
    block(bm, .4, 2.3, EY - R_, EY - R_ + .45, F + .42, F + .50, TAN)
    for x in (.5, 2.2):
        block(bm, x - .05, x + .05, EY - R_, EY - R_ + .40, F, F + .43, SHELL)
    block(bm, 2.8, 3.3, EY - R_, EY - R_ + .10, F + 1.1, F + 1.7, DARK)
    block(bm, x0 - .05, x0 + .10, EY - .62, EY + .62, F, F + 2.12, SHELL)            # inner door, shut
    block(bm, x0 + .08, x0 + .15, EY - .50, EY + .50, F + .1, F + 2.0, TAN)
    block(bm, x0 + .14, x0 + .18, EY - .2, EY + .2, F + 1.35, F + 1.75, DARK)
    rod(bm, (x0 + .2, EY + .38, F + .8), (x0 + .2, EY + .38, F + 1.4), .03, GOLD, 6)
    rod(bm, (1.2, EY - .4, F + 2.45), (1.5, EY - .1, F + 1.35), .03, DARK, 5)          # hanging cable
    rod(bm, (1.5, EY - .1, F + 1.35), (1.3, EY + .2, F + 1.0), .03, DARK, 5)
    block(bm, 1.0, 1.7, EY + .5, EY + .9, F + .9, F + 1.3, WHITE)                      # a crate adrift
    block(bm, .4, .7, EY - .10, EY + .10, F + 2.38, F + 2.44, DRIVE)                   # one lamp, still lit
    pieces.append(loose(bm, "Lock"))
    bm = bmesh.new()
    half = R_ + .04
    m = T((W(EY) + .12, EY + 1.25, F + 1.22)) @ R(7, "X")
    box(bm, m, (.16, half * 1.35, 2.5), WHITE)
    box(bm, m @ T((.10, 0, 0)), (.06, half * 1.0, 1.7), TAN)
    box(bm, m @ T((.14, -.45, 0)), (.05, .08, 1.2), GOLD)
    door = loose(bm, "EntryDoor")

    # two light floats on open struts: the idea that became the trimaran
    bm = bmesh.new()
    fw = curve([(-20, .25), (-14, .8), (-2, 1.35), (12, 1.45), (22, 1.2)])
    for s in (-1, 1):
        cx = curve([(-20, 9.0), (-6, 10.6), (22, 11.2)])
        skip = s > 0
        yy = [-20 + 42 * i / 22 for i in range(23)]
        if skip:                                                     # the port float lost its tail
            yy = [y for y in yy if y < 11]
        loft(bm, [[Vector((s * cx(y) + fw(y) * math.cos(2 * math.pi * (k + .5) / 14), y, -1.0 + fw(y) * .95 * math.sin(2 * math.pi * (k + .5) / 14))) for k in range(14)] for y in yy],
             lambda i, k: BURNT[0] if i is None else TAN if (i // 3 + s) % 4 == 0 else WHITE)
        for y in (-13, -6, 0, 10, 18):
            if skip and y > 11:
                continue
            for z in (-1.4, 1.0):
                a, b = Vector((s * (W(y) - .3), y, z)), Vector((s * (cx(y) - fw(y) + .2), y - 1.0, -1.0 + z * .4))
                if s < 0 and y == 0:                                 # one strut snapped
                    b = a.lerp(b, .55) + Vector((0, .8, .9))
                beam(bm, a, b, .34, .34, WHITE)
            if y < 12 and not (skip and y == 0):
                rod(bm, (s * (W(y) - .3), y, 1.0), (s * (cx(y + 8) - fw(y + 8)), min(y + 7, 11 if skip else 99), -1.2), .10, SHELL, 5)
    pieces.append(loose(bm, "Floats"))
    bm = bmesh.new()                                                 # ribs, dead windows, bridge canopy, fins, engine rings, mast
    for y in (-26, -17, -12.5, .2, 8.2, 12, 22, 27):
        skin_patch(bm, surface, y - .22, y + .22, 12, 348, 1, 36, -.05, .16, TAN)
    for s in (-1, 1):
        for i in range(26):
            y = -16 + i * 1.5
            if abs(y - EY) < 2.6 and s > 0 or (s < 0 and -13 < y < -3) or min(abs(y - q) for q in (-12.5, .2, 8.2, 12, 22)) < .6:
                continue
            skin_patch(bm, surface, y - .30, y + .30, s * 70, s * 86, 1, 1, -.02, .07, SHELL)
            skin_patch(bm, surface, y - .22, y + .22, s * 72, s * 84, 1, 1, .0, .09, CABIN if rng.random() < .05 else DARK)
        for i in range(4):
            y = -26.6 + i * 1.9
            skin_patch(bm, surface, y, y + 1.5, s * 26, s * 58, 1, 3, .0, .10, DARK)
            skin_patch(bm, surface, y - .28, y - .05, s * 22, s * 62, 1, 3, -.05, .24, WHITE)
        for i in range(12):                                          # finned radiators, some gone
            if rng.random() < .25:
                continue
            y = 9 + i * 1.0
            skin_patch(bm, surface, y - .06, y + .06, s * 100, s * 132, 1, 3, 0, .7, SHELL)
    coil = [(28.5, 5.2), (25.6, 5.4), (22.7, 5.4)]
    for y, r in coil:                                                # old-fashioned round field coils about the stern
        n = 28
        for k in range(n):
            if y == 25.6 and 3 < k < 9:                              # broken arc
                continue
            a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            beam(bm, (r * math.cos(a), y, r * math.sin(a)), (r * math.cos(b), y, r * math.sin(b)), .85, .7, TAN if k % 7 else GOLD, (0, 1, 0))
        for k in range(4):
            a = rad(45 + 90 * k)
            rod(bm, (3 * math.cos(a), y, 3 * math.sin(a)), (r * math.cos(a), y, r * math.sin(a)), .14, SHELL, 6)
    for k in range(3):
        a = rad(90 + 120 * k)
        turned(bm, (1.5 * math.cos(a), 29.6, 1.5 * math.sin(a)), (1.5 * math.cos(a), 32.4, 1.5 * math.sin(a)), ((0, .5), (.35, .75), (1, 1.15)), SHELL, 14, DARK)
    rod(bm, (0, 3, 3.6), (0, 3.4, 8.2), .16, SHELL, 8)
    rod(bm, (0, 3.4, 8.2), (1.9, 4.4, 8.9), .10, SHELL, 6)            # bent mast
    dish(bm, (.2, 3.2, 6.6), (.6, -.6, .5), 1.7)
    handrail(bm, [Vector((W(y) * .72, y, U(y) * .74)) for y in (-3, 1, 5, 9)], (.6, 0, 1), 1.0, 2.6)
    for dy in (-1.95, 1.95):
        grab_handle(bm, surface(EY + dy, 97)[0], surface(EY + dy, 97)[1], (0, 0, 1), .9)
    pieces.append(loose(bm, "DerelictFittings"))
    pieces.append(soot([hull], wounds[0][0] + Vector((-1, 0, .5)), wounds[0][2], 9, "SootA"))
    pieces.append(soot([hull], wounds[1][0] + Vector((0, 0, .5)), wounds[1][2], 8, "SootB"))
    for o in [hull, door, *pieces]:
        o.parent = root
        if not o.data.uv_layers:
            unwrap([o])
    soften(hull, 30)
    soften(next(o for o in pieces if o.name.startswith("Floats")), 40)
    aim_marker("Entry_01", root, (W(EY) + 1.6, EY - .64, F), (-1, 0, 0), 1.5)    # stand here, facing in past the jammed door
    for i, (a, b) in enumerate(((-34, -14), (-14, EY - R_ - .3), (EY + R_ + .3, 17), (17, 32.4)), 1):
        convex(f"Collision_Hull_{i}", root, [surface(y, k * 30)[0] for y in (a, (a + b) / 2, b) for k in range(12)])
    ringp = lambda y: [surface(y, k * 30)[0] for k in range(12)]
    convex("Collision_LockRoof", root, [Vector((p.x, p.y, max(p.z, F + 2.45))) for y in (EY - 2, EY + 2) for p in ringp(y)])
    convex("Collision_LockFloor", root, [Vector((p.x, p.y, min(p.z, F))) for y in (EY - 2, EY + 2) for p in ringp(y)])
    collision("Collision_LockBack", root, -4.0, x0 + .15, EY - 2, EY + 2, F, F + 2.45)
    for s in (-1, 1):
        collision(f"Collision_Float_{'Port' if s > 0 else 'Starboard'}", root, s * 8.8, s * 12.6, -20, 11 if s > 0 else 22, -2.4, .4)
    collision("Collision_EntryDoor", root, W(EY), W(EY) + .3, EY + .25, EY + 2.3, F, F + 2.5)
    tidy(root)
    export("space/derelict", root)
    report(root, "derelict")
    print("CHECK derelict size", size(root), "clear entry %.2f m wide by 2.4 m" % (EY + 1.25 - half * .675 - (EY - R_)))
    st = Stage()
    st.space_light()
    st.lamp("POINT", 45, (1, .50, .16), (.9, EY, F + 2.0), .15)
    st.shoot("33_derelict", (52, -56, 30), (.5, -2, -.5), 44)
    if "close" in OPT:
        st.shoot("c33_entry", (12, 2.2, 1.6), (2.5, EY, F + 1.2), 45)
        st.shoot("c33_breach", (-19, -20, 11), (-2, -7, 1), 45)
    save("space/derelict")


# ---------------------------------------------------------------- the beacon
def beacon():
    start()
    root = empty("Beacon")
    bm = bmesh.new()
    turned(bm, (0, 0, -7.2), (0, 0, -1.4), ((0, .35), (.06, .75), (.22, 1.15), (.55, 1.55), (.80, 1.95), (.93, 2.05), (1, 1.75)), WHITE, 32)     # reactor and gyros
    for z, r in ((-5.6, 1.36), (-2.0, 2.09)):
        ring(bm, (0, 0, z), (0, 0, 1), ((-.13, r - .2), (.13, r - .2), (.13, r + .05), (-.13, r + .05)), TAN, 32)
    ring(bm, (0, 0, -3.15), (0, 0, 1), ((-.06, 1.6), (.06, 1.6), (.06, 1.95), (-.06, 1.95)), DRIVE, 32)
    turned(bm, (0, 0, -1.45), (0, 0, -.9), ((0, 1.7), (.4, 1.2), (1, 1.05)), TAN, 24)
    for k in range(3):                                               # three swept fins that echo the three hulls: finned radiators at their roots
        e = R(k * 120 + 30, "Z")
        rows = []
        for i in range(9):
            u = i / 8
            y0, z0 = 1.6 + 4.1 * u, -4.6 + 2.0 * u ** 1.7
            c, t = 2.1 * (1 - u) ** .8 + .55, .20 * (1 - u) + .06
            rows.append([e @ Vector((a * t, y0, z0 + b * c)) for a, b in ((0, 1), (1, .35), (1, -.35), (0, -1), (-1, -.35), (-1, .35))])
        loft(bm, rows, lambda i, k: GOLD if i == 7 else WHITE)
        for i in range(7):
            y = 1.9 + i * .30
            for s in (-1, 1):
                beam(bm, e @ Vector((s * .15, y, -5.2 + .1 * i)), e @ Vector((s * .15, y, -3.3 + .06 * i)), .055, .34, SHELL, e.to_3x3() @ Vector((1, 0, 0)))
        tip = e @ Vector((0, 5.75, -2.6))
        turned(bm, tip - Vector((0, 0, .75)), tip + Vector((0, 0, .75)), ((0, .10), (.18, .24), (.82, .24), (1, .10)), WHITE, 12)
        turned(bm, tip + Vector((0, 0, .70)), tip + Vector((0, 0, 1.05)), ((0, .14), (.5, .19), (1, .05)), DRIVE, 12)
        for d in ((0, 1, 0), (1, 0, 0), (-1, 0, 0)):                 # station-keeping jets
            d = e.to_3x3() @ Vector(d)
            nozzle(bm, tip + d * .18, d, .42)
        rod(bm, e @ Vector((0, 1.2, -1.2)), e @ Vector((0, .75, 5.0)), .11, WHITE, 8)       # mast legs
        for i in range(5):
            z0, z1 = -1.1 + i * 1.22, .1 + i * 1.22
            f = lambda z: 1.2 - .45 * (z + 1.2) / 6.2
            e2 = R(k * 120 + 150, "Z")
            rod(bm, e @ Vector((0, f(z0), z0)), e2 @ Vector((0, f(z1), z1)), .05, SHELL, 5)
            rod(bm, e @ Vector((0, f(z1), z1)), e2 @ Vector((0, f(z1), z1)), .05, SHELL, 5)
    rod(bm, (0, 0, -1), (0, 0, 5.2), .16, SHELL, 10)
    ring(bm, (0, 0, 5.1), (0, 0, 1), ((0, .2), (.22, .2), (.22, 1.55), (0, 1.35)), WHITE, 28)
    ring(bm, (0, 0, 5.1), (0, 0, 1), ((.20, 1.36), (.32, 1.36), (.32, 1.50), (.20, 1.50)), GOLD, 28)
    for k in range(6):                                               # lantern cage and cap
        e = R(k * 60, "Z")
        rod(bm, e @ Vector((1.30, 0, 5.25)), e @ Vector((1.22, 0, 7.95)), .06, WHITE, 8)
    turned(bm, (0, 0, 7.85), (0, 0, 9.3), ((0, 1.45), (.12, 1.55), (.35, 1.15), (.62, .35), (.7, .12), (1, .04)), WHITE, 28)
    rod(bm, (0, 0, 9.2), (0, 0, 10.9), .035, SHELL, 6)
    dish(bm, (0, -.9, 2.2), (0, -1, .35), 1.0)
    # service panel, handrails and a foot bar: where a player docks by hand
    p = Vector((0, -2.02, -2.55))
    block(bm, -.52, .52, -2.16, -1.7, -3.0, -2.15, SHELL)
    block(bm, -.44, .44, -2.20, -2.14, -2.92, -2.23, DARK)
    block(bm, -.36, .08, -2.225, -2.19, -2.80, -2.36, DRIVE)
    for i in range(3):
        block(bm, .16, .34, -2.235, -2.19, -2.80 + i * .16, -2.70 + i * .16, GOLD if i == 1 else CABIN)
    for s in (-1, 1):
        grab_handle(bm, (s * .82, -1.86, -2.55), (s * .35, -1, 0), (0, 0, 1), .8)
    rod(bm, (-.45, -1.85, -3.72), (.45, -1.85, -3.72), .035, GOLD, 8)
    for s in (-1, 1):
        rod(bm, (s * .45, -1.85, -3.72), (s * .45, -1.2, -3.72), .035, GOLD, 8)
    soften(finish(bm, "BeaconBody", root), 34)
    bm = bmesh.new()
    turned(bm, (0, 0, -1.05), (0, 0, 1.05), ((0, .10), (.08, .30), (.35, .50), (.65, .50), (.92, .30), (1, .10)), DRIVE, 20)
    lamp = soften(finish(bm, "BeaconLamp", root, loc=(0, 0, 6.6)), 60)
    bm = bmesh.new()
    ring(bm, (0, 0, 0), (0, 0, 1), ((-.10, .86), (.10, .86), (.10, .96), (-.10, .96)), DRIVE, 32)
    halos = []
    for i, z in enumerate((5.75, 6.6, 7.45)):
        ob = finish(bm.copy(), f"BeaconRing_{i + 1}", root, loc=(0, 0, z))
        halos.append(ob)
    bm.free()
    aim_marker("Interact_01", root, (0, -2.75, -3.72), (0, 1, 0), 1)             # boots on the bar, facing the panel
    convex("Collision_Body", root, [Vector((r * math.cos(a), r * math.sin(a), z)) for z, r in ((-7.2, .6), (-4.0, 1.75), (-2.0, 2.15), (-1.0, 1.3)) for a in [k * math.pi / 5 for k in range(10)]])
    convex("Collision_Mast", root, [Vector((r * math.cos(a), r * math.sin(a), z)) for z, r in ((-1.0, 1.25), (5, .9)) for a in [k * math.pi / 3 for k in range(6)]])
    convex("Collision_Lantern", root, [Vector((r * math.cos(a), r * math.sin(a), z)) for z, r in ((5.1, 1.5), (8.1, 1.6), (9.3, .1)) for a in [k * math.pi / 4 for k in range(8)]])
    for k in range(3):
        convex(f"Collision_Fin_{k + 1}", root, [R(k * 120 + 30, "Z") @ Vector((x, y, z)) for x in (-.25, .25) for y, z in ((1.5, -7.0), (1.5, -2.0), (6.1, -3.4), (6.1, -1.6))])
    unwrap(root.children_recursive)
    clip(lamp, "Beacon_Pulse", "scale", -1, [(0, (.55,) * 3), (.5, (1.0,) * 3), (.8, (1.0,) * 3), (2.0, (.55,) * 3), (4.0, (.55,) * 3)])
    for i, ob in enumerate(halos):                                   # light runs up the three rings, one after another
        a = .15 + i * .22
        clip(ob, "Beacon_Pulse", "scale", -1, [(0, (.60,) * 3), (a, (.60,) * 3), (a + .4, (1.22,) * 3), (a + 1.5, (.60,) * 3), (4.0, (.60,) * 3)])
    export("space/beacon", root)
    report(root, "beacon")
    print("CHECK beacon size", size(root))
    st = Stage()
    st.space_light()
    pose(Beacon_Pulse=.62)
    st.lamp("POINT", 260, (1, .45, .10), (0, 0, 6.6), .8)
    st.shoot("34_beacon", (20, -35, 11), (0, 0, 2.1), 42)
    if "close" in OPT:
        st.shoot("c34_panel", (2.6, -7.5, -1.6), (0, -1.6, -2.7), 50)
    pose()
    save("space/beacon")


# ---------------------------------------------------------------- satellites
def cooling(bm, a, b, r, count=7):
    """Reactor heat sink: a stack of thin pale ribs, belled like a lantern, threaded on coolant pipes over a dull warm core."""
    a, b = Vector(a), Vector(b)
    m, long = axis_frame(a, b)
    rod(bm, a, b, r * .60, DRIVE, 20)
    for i in range(count):
        u = i / (count - 1)
        rr = r * (.80 + .20 * math.sin(math.pi * u))
        c, d = a.lerp(b, u), (b - a).normalized()
        turned(bm, c - d * .032, c + d * .032, ((0, rr - .03), (.5, rr), (1, rr - .03)), WHITE if i % 3 else TAN, 28)
    for k in range(4):
        q = m.to_3x3() @ Vector((math.cos(math.pi * (k / 2 + .25)), 0, math.sin(math.pi * (k / 2 + .25)))) * r * .72
        rod(bm, a + q - d * .10, b + q + d * .10, .055, GOLD, 8)


def satellites():
    start()
    a = empty("SatelliteA")
    bm = bmesh.new()                                                 # surveyor: telescope along -Y with an open sunshade
    turned(bm, (0, 1.6, 0), (0, -4.6, 0), ((0, 1.0), (.05, 1.25), (.30, 1.25), (.33, 1.08), (.96, 1.08), (.97, 1.16), (1, 1.16)), WHITE, 36, DARK)
    n = 36
    vs = [[], []]
    for j, (rr) in enumerate((1.16, 1.06)):                          # slanted shade, longer on its upper side
        for y_of in (0, 1):
            row = []
            for k in range(n):
                q = 2 * math.pi * k / n
                y = -4.55 if y_of == 0 else -5.6 - .85 * math.sin(q)
                row.append(bm.verts.new((rr * math.cos(q), y, rr * math.sin(q))))
            vs[j].append(row)
    faces = []
    for r0, r1, m in ((vs[0][0], vs[0][1], WHITE), (vs[0][1], vs[1][1], GOLD), (vs[1][1], vs[1][0], DARK)):
        for k in range(n):
            f = bm.faces.new((r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k]))
            f.material_index = m
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f in faces:
        c = f.calc_center_median()
        out = Vector((c.x, 0, c.z)).normalized()
        if f.material_index != GOLD and f.normal.dot(out) * (1 if f.material_index == WHITE else -1) < 0:
            f.normal_flip()
    turned(bm, (0, -4.63, 0), (0, -4.66, 0), ((0, 1.02), (1, 1.02)), DARK, 32)
    turned(bm, (0, -4.66, 0), (0, -4.74, 0), ((0, .80), (.6, .74), (1, .3)), CABIN, 32)
    ring(bm, (0, -4.66, 0), (0, 1, 0), ((-.14, .84), (.06, .84), (.06, .96), (-.14, .96)), GOLD, 32)
    for y in (-3.4, -1.9, -.35, 1.1):
        r = 1.08 if y < -.45 else 1.25
        ring(bm, (0, y, 0), (0, 1, 0), ((-.09, r - .05), (.09, r - .05), (.09, r + .07), (-.09, r + .07)), TAN, 36)
    turned(bm, (0, 1.5, 0), (0, 2.6, 0), ((0, 1.0), (.5, .62), (1, .5)), TAN, 24)
    for k in range(4):                                               # truss boom to the reactor, well away from the optics
        e = R(45 + 90 * k, "Y")
        rod(bm, e @ Vector((.42, 2.5, 0)), e @ Vector((.32, 5.0, 0)), .05, WHITE, 6)
        for i in range(3):
            e2 = R(135 + 90 * k, "Y")
            rod(bm, e @ Vector((.41, 2.6 + i * .8, 0)), e2 @ Vector((.36, 3.4 + i * .8, 0)), .028, SHELL, 5)
    turned(bm, (0, 4.9, 0), (0, 6.4, 0), ((0, .40), (.12, .62), (.8, .62), (1, .3)), WHITE, 24)
    ring(bm, (0, 5.25, 0), (0, 1, 0), ((-.05, .58), (.05, .58), (.05, .68), (-.05, .68)), DRIVE, 24)
    cooling(bm, (0, 5.42, 0), (0, 6.42, 0), 1.18)
    for s in (-1, 1):                                                # side instruments and jets
        turned(bm, (s * 1.42, .9, .5), (s * 1.42, -1.3, .5), ((0, .22), (.1, .30), (.85, .30), (1, .34)), TAN, 18, DARK)
        rod(bm, (s * 1.42, -1.29, .5), (s * 1.42, -1.33, .5), .22, DRIVE, 16)
        rod(bm, (s * 1.1, .2, .4), (s * 1.42, .2, .5), .12, SHELL, 8)
        for z in (-1, 1):
            nozzle(bm, (s * .95, 1.35, z * .85), (s * .7, 0, z * .7), .55)
    rod(bm, (0, .4, 1.2), (0, .4, 2.2), .07, SHELL, 8)
    dish(bm, (0, .4, 2.15), (.25, .2, 1), .95)
    rod(bm, (.4, .6, -1.2), (1.1, 1.0, -3.4), .035, SHELL, 6)
    rod(bm, (-.4, .6, -1.2), (-1.1, 1.0, -3.4), .035, SHELL, 6)
    for y in (-.1, .7):
        grab_handle(bm, (0, y, -1.25), (0, 0, -1), (1, 0, 0), .7)
    soften(finish(bm, "SurveyorBody", a), 34)
    collision("Collision_Telescope", a, -1.3, 1.3, -6.5, 1.8, -1.3, 1.3)
    collision("Collision_Reactor", a, -1.35, 1.35, 1.8, 6.4, -1.35, 1.35)
    empty("Interact_01", a, (0, .3, -2.9))
    unwrap(a.children_recursive)
    export("space/satellite_a", a)
    report(a, "satellite_a")
    print("CHECK satellite_a size", size(a))
    bpy.data.objects["Interact_01"].name = "SatelliteA_Interact"     # frees the name for the second file

    b = empty("SatelliteB")
    bm = bmesh.new()                                                 # relay: ribbed dish, feed tripod, keel with a reactor below
    RAD, DEEP = 5.2, 1.7

    def bowl(r, q):
        x = Vector((r * math.cos(rad(q)), r * math.sin(rad(q)), DEEP * (r / RAD) ** 2))
        return x, Vector((-2 * DEEP * r / RAD ** 2 * math.cos(rad(q)), -2 * DEEP * r / RAD ** 2 * math.sin(rad(q)), 1)).normalized()
    skin_patch(bm, bowl, .5, RAD, 0, 359.99, 7, 48, -.05, .02, WHITE)
    for k in range(16):
        q = k * 22.5
        d = 1.0
        for i in range(6):
            r0, r1 = .6 + i * (RAD - .6) / 6, .6 + (i + 1) * (RAD - .6) / 6
            p0, n0 = bowl(r0, q)
            p1, n1 = bowl(r1, q)
            beam(bm, p0 - n0 * .20, p1 - n1 * (.20 - .08 * (i + 1) / 6), .09, .34, TAN if k % 4 else GOLD, n0)
    for r in (2.6, RAD):
        z = DEEP * (r / RAD) ** 2
        ring(bm, (0, 0, z), (0, 0, 1), ((-.20, r - .06), (.05, r - .06), (.05, r + .10), (-.20, r + .10)), GOLD if r == RAD else TAN, 48)
    for k in range(3):
        q = rad(k * 120 + 30)
        p = Vector((3.9 * math.cos(q), 3.9 * math.sin(q), DEEP * (3.9 / RAD) ** 2))
        rod(bm, p, (.25 * math.cos(q), .25 * math.sin(q), 5.0), .075, WHITE, 8)
    turned(bm, (0, 0, 4.7), (0, 0, 5.9), ((0, .55), (.2, .62), (.5, .42), (1, .22)), WHITE, 20)
    turned(bm, (0, 0, 4.72), (0, 0, 4.45), ((0, .45), (.6, .38), (1, .15)), DRIVE, 20)
    turned(bm, (0, 0, .35), (0, 0, -3.2), ((0, .75), (.12, 1.05), (.55, 1.25), (.88, 1.0), (1, .6)), WHITE, 28)
    ring(bm, (0, 0, -1.6), (0, 0, 1), ((-.1, 1.15), (.1, 1.15), (.1, 1.32), (-.1, 1.32)), TAN, 28)
    for k in range(3):                                               # three horns that talk to ships and to other relays
        e = R(k * 120, "Z")
        rod(bm, e @ Vector((1.1, 0, -1.3)), e @ Vector((3.0, 0, -2.2)), .10, SHELL, 8)
        turned(bm, e @ Vector((2.9, 0, -2.0)), e @ Vector((4.0, 0, -3.0)), ((0, .20), (.25, .24), (1, .62)), WHITE, 18, DARK)
        turned(bm, e @ Vector((3.75, 0, -2.77)), e @ Vector((3.97, 0, -2.97)), ((0, .36), (1, .30)), DRIVE, 14)
        e = R(k * 120 + 60, "Z")
        d = e.to_3x3() @ Vector((1, 0, 0))
        nozzle(bm, e @ Vector((1.15, 0, -2.4)), d, .5)
    rod(bm, (0, 0, -3.1), (0, 0, -8.0), .20, WHITE, 12)               # keel boom, reactor and its ring of fins
    for i in range(6):
        z = -3.5 - i * .75
        ring(bm, (0, 0, z), (0, 0, 1), ((-.05, .18), (.05, .18), (.05, .34), (-.05, .34)), TAN, 14)
    turned(bm, (0, 0, -7.8), (0, 0, -9.8), ((0, .30), (.12, .72), (.8, .72), (1, .35)), WHITE, 24)
    ring(bm, (0, 0, -8.2), (0, 0, 1), ((-.06, .68), (.06, .68), (.06, .80), (-.06, .80)), DRIVE, 24)
    cooling(bm, (0, 0, -8.42), (0, 0, -9.72), 1.38, 9)
    for k in (0, 1):
        grab_handle(bm, (0, -1.2, -1.0 - k * 1.3), (0, -1, 0), (1, 0, 0), .7)
    soften(finish(bm, "RelayBody", b), 34)
    convex("Collision_Dish", b, [Vector((r * math.cos(k * math.pi / 6), r * math.sin(k * math.pi / 6), z)) for r, z in ((.8, -.3), (5.3, 1.4), (5.3, 1.8)) for k in range(12)])
    convex("Collision_Feed", b, [Vector((r * math.cos(k * math.pi / 3), r * math.sin(k * math.pi / 3), z)) for r, z in ((3.9, 1.0), (.7, 5.9)) for k in range(6)])
    collision("Collision_Body", b, -1.3, 1.3, -1.3, 1.3, -3.2, .3)
    collision("Collision_Keel", b, -1.5, 1.5, -1.5, 1.5, -9.8, -3.2)
    empty("Interact_01", b, (0, -2.7, -2.7), R(180, "Z"))
    unwrap(b.children_recursive)
    export("space/satellite_b", b)
    report(b, "satellite_b")
    print("CHECK satellite_b size", size(b))

    st = Stage()                                                     # both together, over the home world when it is built
    st.space_light()
    planet = os.path.join(HERE, "home-system", "bodies", "islen.glb")
    if os.path.exists(planet):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=planet)
        ball = next(o for o in bpy.data.objects if o not in before and not o.parent)
        r = max(max(o.dimensions) for o in bpy.data.objects if o not in before) / 2
        ball.matrix_world = T((-330, 900, -560)) @ R(20, "X") @ Matrix.Scale(520 / max(r, 1e-6), 4)
    a.matrix_world = T((-7.2, -4, .6)) @ R(-128, "Z") @ R(14, "X")
    b.matrix_world = T((6.2, 5, .8)) @ R(28, "Y") @ R(24, "X")
    st.shoot("35_satellites", (2.5, -33, 9), (-.3, 1, .1), 46)
    a.matrix_world = b.matrix_world = Matrix()
    b.location.x = 14
    save("space/satellites")


for what in ONLY:
    globals()[what]()
