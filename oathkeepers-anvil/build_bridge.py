"""Builds the bridge of Oathkeeper's Anvil: an armoured room behind seven tall, deep-framed ports that wrap round the front.

Run:  blender --background --factory-startup --python-exit-code 1 --python build_bridge.py
      optional, after `--`: --only 12_bridge_wide, --out DIR, --draft

Writes oathkeepers_anvil_bridge.blend, .glb and renders 12 to 14. Origin at the middle of the floor, forward is -Y, metres.
Eight places, the crisis crew in crew-profile.md: Seat_01 helm, Seat_02 the Forehand, Seat_03 guns, Seat_04 armour and shields,
Seat_05 engines, Seat_06 boats and breaching, Stand_01 lookout, Stand_02 caller. Stand_03 is
nobody's post: it is the railed place at the glass where the Forehand goes to look. Everyone has the same seat; the back row sits
42 cm higher so it sees over the front one. The front wall leans with the hull. Ship_Origin marks where the ship's own origin lies.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brannoc import *  # noqa: E402,F403
import build_character as people  # noqa: E402
from heads import tint  # noqa: E402

ONLY, OUT = options(sys.argv)
scene = people.scene
root = empty("OathkeepersAnvilBridge", 2)
GLASS = bay_glass()
MATS[GLASS].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0     # coated, so cabin lamps do not glare in the panes
BRIDGE_FRONT = -26.6                                                            # BRIDGE_Y in build_ship.py
rake_y = lambda y: y - RAKE * BRIDGE_Z
W, YF, YB, H = 5.6, -3.78, 3.7, 2.80                                            # half width, window wall, back wall, ceiling
YO, YS, RISE = YF - WALL, YF - WALL + 2.09, .42                                  # outer face, where the side walls start, height of the back row
lift = lambda i: RISE if i > 2 else 0
SEATS = [(-2.2, -1.72), (0, -1.72), (2.2, -1.72), (-1.1, 1.40), (1.1, 1.40), (3.3, 1.40)]
FL, CE = frame((0, 0, 0), Z, Y), frame((0, 0, H), -Z, Y)
bm = bmesh.new()

# ---- front wall, 42 cm thick, with the seven ports of the hull; openings widen outward, so frames hide less
n_ = bridge_ports()[-1][1]
run = Vector((-n_.y, n_.x, 0))
IN = [Vector((3.97, .42, 0)), Vector((5.6, 2.09, 0))]                          # inner corners of a cheek, before moving to the room
OUTC = [Vector((HEAD_TURN, 0, 0)), Vector((HEAD_SIDE, HEAD_BACK, 0))]


def room(p, s=1):
    return Vector((s * p.x, p.y + YO, 0))


def upright(plan, z0, z1, mat):
    skin(bm, [[p + Vector((0, 0, z)) for p in plan] for z in (z0, z1)], mat)


walls = [([room(IN[0], -1), room(IN[0]), room(OUTC[0]), room(OUTC[0], -1)], [i * PORT_PITCH for i in range(-2, 3)], PORT_W, X, Vector((0, YF, 0)), Vector((0, YO, 0)))]
for s in (-1, 1):
    r_ = Vector((s * run.x, run.y, 0))
    c_ = room(Vector((4.785, 1.255, 0)), s)
    walls.append(([room(IN[0], s), room(IN[1], s), room(OUTC[1], s), room(OUTC[0], s)], [0], CHEEK_W, r_, c_, c_ + Vector((s * n_.x, n_.y, 0)) * WALL))
for plan, centres, w_, along, ci, co in walls:
    upright(plan, 0, PORT_Z0, SCORCH)
    upright(plan, PORT_Z1, H + .06, SCORCH)
    edge_i, edge_o = plan[0], plan[3]
    for q in centres:                                                          # solid between one opening and the next
        upright([edge_i, ci + along * (q - w_ / 2), co + along * (q - w_ / 2 - .05), edge_o], PORT_Z0, PORT_Z1, SCORCH)
        edge_i, edge_o = ci + along * (q + w_ / 2), co + along * (q + w_ / 2 + .05)
    upright([edge_i, plan[1], plan[2], edge_o], PORT_Z0, PORT_Z1, SCORCH)
    inward = (ci - co).normalized()
    mid_, tall = (PORT_Z0 + PORT_Z1) / 2, PORT_Z1 - PORT_Z0
    for q in centres:
        f = frame(ci + along * q + Vector((0, 0, mid_)), inward, Z)
        for u, v, w, h in ((0, tall / 2 + .04, w_ + .16, .08), (0, -tall / 2 - .04, w_ + .16, .08), (-w_ / 2 - .04, 0, .08, tall), (w_ / 2 + .04, 0, .08, tall)):
            plate(bm, f, u, v, w, h, .035, OX, .012, base=0)
        for u in (-1, 1):                                                      # bolts through the armour
            for k in range(7):
                turned(bm, f @ Matrix.Translation((u * (w_ / 2 + .04), (k - 3) * .27, .035)), [(.022, 0), (.022, .010), (.012, .018)], BRASS, 6)
        for t in (.17, .29):                                                   # two layers of armoured glass
            skin(bm, [[ci + along * (q + a * (w_ / 2 + .02)) - inward * (t + d) + Vector((0, 0, z)) for a, z in ((-1, PORT_Z0 - .01), (1, PORT_Z0 - .01), (1, PORT_Z1 + .01), (-1, PORT_Z1 + .01))] for d in (0, .03)], GLASS)
    half = (plan[1] - plan[0]).length / 2
    plate(bm, frame(ci + Vector((0, 0, PORT_Z1 + .21)), inward, Z), 0, 0, 2 * half - .5, .07, .07, WINDOW, .02, base=0)     # soft light over the ports
    plate(bm, frame(ci + Vector((0, 0, .30)), inward, Z), 0, 0, 2 * half - .4, .30, .05, IRON, .02, base=0)
for s in (-1, 1):                                                              # braced corner posts
    p = room(IN[0], s)
    skin(bm, [[p + Vector((s * dx, dy, z)) for dx, dy in ((-.10, -.02), (.09, .09), (.05, .16), (-.08, .10))] for z in (0, H)], IRON)
for v in bm.verts:                                                             # leans forward with the hull
    v.co.y -= RAKE * v.co.z
finish(bm, "BridgeFront", root)
bm = bmesh.new()

# ---- shell: walls that lean in at the shoulder, bent frames, plated floor
SEC = [(W, 0), (W, 1.55), (W - .75, H), (0, H)]
for s in (-1, 1):
    skin(bm, [[Vector((s * x, y - (RAKE * z if y < 0 else 0), z)) for x, z in (SEC[0], SEC[1], SEC[2], (W - .72, H + .10), (W + .10, 1.58), (W + .10, 0))] for y in (YS, YB)], IRON)
    for y in (-1.98, .13, 2.45):
        skin(bm, [[Vector((s * x, y + d - (RAKE * z if y < -1.9 else 0), z)) for x, z in ((W, 0), (W - .24, 0), (W - .20, 1.45), (W - .88, H - .16), (0, H - .16), (0, H), (W + .10, H), (W + .10, 1.55))] for d in (-.13, .13)], SCORCH)
        plate(bm, frame((s * (W - .22), y, 0), -s * X, Z if y > -1.9 else Vector((0, -RAKE, 1))), 0, .72, .16, 1.0, .05, BRASS, .02, base=-.04)
for z0, z1, back, mat in ((H, H + .06, YB, IRON), (-.30, 0, YB + .4, SOOT)):    # ceiling and floor follow the slanted cheeks
    d_ = RAKE * max(z0, 0)
    skin(bm, [[Vector((s * x, y, z)) for s, x, y in ((-1, W, back), (-1, W, YS - d_), (-1, 4.02, YF - .2 - d_), (1, 4.02, YF - .2 - d_), (1, W, YS - d_), (1, W, back))] for z in (z0, z1)], mat)
inside = lambda y: W if y > YS else 3.97 + (y - YF) * .976                     # half width of the room at y
for i in range(7):                                                             # deck plates with a gripping centre strip
    for j in range(5):
        x, y = (i - 3) * 1.58, YF + .78 + j * 1.48
        if abs(x) + .6 > inside(y - .5):
            continue
        plate(bm, FL, x, y, 1.53, 1.43, .012, IRON if (i + j) % 2 else SCORCH, .008, base=-.02)
        for a in (-.68, .68):
            for b in (-.63, .63):
                turned(bm, frame((x + a, y + b, .010), Z, Y), [(.026, 0), (.026, .004), (.016, .007)], ASH, 6)
for y in (-.50, YB - .70):                                           # walkways between the rows, edged in brass
    for q in (-.52, .52):
        plate(bm, FL, 0, y + q * .8, 2 * W - 1.0, .035, .016, BRASS, .003, base=0)
for x in (-3.3, 0, 3.3):                                                       # ceiling lamps, cable trays and grab rails
    plate(bm, CE, x, 0, .34, 6.2, .10, SCORCH, .04, base=0)
    for y in (-1.3, 1.2):
        plate(bm, CE, x, y, .20, 1.9, .115, WINDOW, .02, base=0)
for x in (-1.65, 1.65):
    for y0_, y1_ in ((-2.3, -.3), (.2, 2.2)):
        rod(bm, (x, y0_, 2.40), (x, y1_, 2.40), .024, BRASS, 8)
        for y in (y0_ + .1, y1_ - .1):
            rod(bm, (x, y, 2.40), (x, y, H), .018, BRASS, 8)
    for q in (-.12, 0, .12):
        rod(bm, (x + q, YF - .1, H - .07), (x + q, YB, H - .07), .035, SOOT if q else BRASS, 8)


# ---- stations
def screen(fr, u, v, w, h, seed):
    """Abstract readout: a dark face with bars, traces and blocks, never letters."""
    r = random.Random(seed)
    plate(bm, fr, u, v, w + .04, h + .04, .022, IRON, .008, base=0)
    plate(bm, fr, u, v, w, h, .026, SOOT, .002, base=0)
    kind, n = seed % 3, 6
    if kind == 0:
        for i in range(n):
            k = r.uniform(.25, .9)
            plate(bm, fr, u + (i - (n - 1) / 2) * w / (n + .6), v - h * .42 + h * .42 * k, w / n * .55, h * .84 * k, .029, EMBER if i != 2 else WINDOW, .001, base=.02)
    elif kind == 1:
        for i in range(4):
            k = r.uniform(.4, .92)
            plate(bm, fr, u - w * .46 + w * .46 * k, v + (i - 1.5) * h * .22, w * .92 * k, h * .08, .029, EMBER if i % 2 else WINDOW, .001, base=.02)
    else:
        turned(bm, fr @ Matrix.Translation((u, v, .02)), [(h * .40, 0), (h * .40, .008), (h * .34, .008), (h * .34, .004)], EMBER, 20, caps=(SOOT, SOOT))
        plate(bm, fr, u, v, h * .10, h * .10, .031, WINDOW, .001, base=.02, rot=.78)
        plate(bm, fr, u + w * .36, v, w * .10, h * .7, .029, EMBER, .001, base=.02)


def seat(x, y, lead):
    """Deep shock-mounted seat: everyone's is the same. The Forehand's harness is oxblood, nothing more."""
    at = lambda px, py, pz: Vector((x + px, y + py, pz))
    block(bm, (x - .34, x + .34), (y - .22, y + .40), (0, .06), ASH, .02)
    for sx in (-1, 1):                                                         # shock struts
        for ya, yb in ((-.16, -.05), (.32, .20)):
            rod(bm, at(sx * .26, ya, .05), at(sx * .22, yb, .24), .022, ASH, 10)
            rod(bm, at(sx * .26, ya, .05), at(sx * .245, ya + (yb - ya) * .4, .13), .034, BRASS, 10)
    skin(bm, [[at(px * w, py, pz) for px, py, pz in ((-1, -.30, a), (1, -.30, a), (1, .30, a - .02), (-1, .30, a - .02))] for w, a in ((.36, .19), (.40, .24), (.38, .28))], IRON)
    skin(bm, [[at(px * w, py * k, z) for px, py in ((-1, -.29), (1, -.29), (1, .24), (-1, .24))] for w, k, z in ((.30, 1, .26), (.32, 1.02, .30), (.29, .95, .335))], SCORCH)
    for sx in (-1, 1):                                                         # bolsters hold the hips and shoulders
        skin(bm, [[at(sx * px, py, pz) for px, pz in ((.33, .26), (.41, .26), (.41, .44), (.36, .47), (.33, .42))] for py in (-.24, .28)], IRON)
        skin(bm, [[at(sx * px, py + .06 * (pz - .4), pz) for px, py in ((.30, .12), (.40, .10), (.41, .34), (.32, .34))] for pz in (.42, .60, 1.00, 1.14)], IRON)
    skin(bm, [[at(px * w, .235 + dy + .10 * (z - .3), z) for px, dy in ((-1, 0), (1, 0), (.94, .10), (-.94, .10))] for w, z in ((.33, .28), (.35, .40), (.36, .95), (.31, 1.17), (.26, 1.20))], IRON)
    for z in (.45, .60, .75, .90):                                             # stitched pads, split down the middle to leave room for a braid
        for sx in (-1, 1):
            plate(bm, frame(at(sx * .165, .235 + .10 * (z - .3), z), (0, -1, .1), Z), 0, 0, .225, .135, .045, SCORCH, .022, base=0)
    for sx in (-1, 1):                                                         # harness, waiting open over the seat back
        plate(bm, frame(at(sx * .155, .300, 1.03), (0, -1, .1), Z), 0, 0, .055, .30, .055, OX if lead else BRASS, .008, base=0)
        plate(bm, frame(at(sx * .300, -.02, .345), (0, 0, 1), Y), 0, 0, .10, .20, .03, OX if lead else BRASS, .008, base=0)


def console(x, y, seed):
    """Low sloped desk ahead of a seat: its top stays under the window sill so nobody loses the view."""
    at = lambda px, py, pz: Vector((x + px, y + py, pz))
    prof = [(-.62, 0), (-.34, 0), (-.40, .28), (-.30, .50), (-.36, .54), (-.80, .74), (-.88, .70), (-.80, .20)]
    skin(bm, [[at(px, py - .10, pz) for py, pz in prof] for px in (-.62, -.56, .56, .62)], [SCORCH, IRON, SCORCH], (SCORCH, SCORCH))
    top = frame(at(0, -.68, .640), (0, .414, .91), (0, -.91, .414))
    for u in (-.31, .31):
        screen(top, u, .07, .42, .22, seed * 2 + (u > 0))
    plate(bm, top, 0, .06, .10, .26, .03, OX, .01, base=0)
    for u in (-.42, -.28, .28, .42):                                           # heavy knobs, sized for heavy hands
        turned(bm, top @ Matrix.Translation((u, -.150, 0)), [(.030, 0), (.030, .022), (.020, .032)], BRASS, 12)
    for u in (-.09, .09):                                                      # paired throw levers in slotted guards
        plate(bm, top, u, -.120, .06, .16, .018, SOOT, .005, base=0)
        rod(bm, top @ Vector((u, -.13, .01)), top @ Vector((u, -.17, .13)), .010, ASH, 8)
        turned(bm, frame(top @ Vector((u, -.17, .13)), top.to_3x3() @ Vector((0, -.3, 1)), Y), [(.020, -.01), (.024, .01), (.020, .035)], OX, 10)
    for sx in (-1, 1):
        rod(bm, at(sx * .59, -.40, .56), at(sx * .59, -.40, .70), .016, BRASS, 8)
        rod(bm, at(sx * .59, -.40, .70), at(sx * .59, -.62, .80), .016, BRASS, 8)
        rod(bm, at(sx * .59, -.62, .80), at(sx * .59, -.72, .74), .016, BRASS, 8)


block(bm, (-1.98, 4.18), (.34, 2.16), (0, RISE - .012), SCORCH, .02)             # the back row's step, with a tread along the rear and warm light under its lip
block(bm, (-1.98, 4.18), (2.16, 2.46), (0, RISE / 2), IRON, .015)
for i in range(4):
    plate(bm, FL, -1.98 + 1.54 * (i + .5), 1.25, 1.49, 1.77, RISE, IRON if i % 2 else SCORCH, .008, base=RISE - .02)
plate(bm, frame((1.10, .34, RISE - .10), -Y, Z), 0, 0, 5.8, .035, .02, WINDOW, .004, base=0)
for y, z in ((.36, RISE), (2.14, RISE), (2.44, RISE / 2)):
    plate(bm, FL, 1.10, y, 6.10, .035, z + .010, BRASS, .003, base=z - .01)
main, low_, high_ = bm, bmesh.new(), bmesh.new()
for i, (x, y) in enumerate(SEATS):
    bm = high_ if lift(i) else low_
    seat(x, y, i == 1)
    console(x, y, i + 1)
    empty(f"Seat_{i + 1:02d}", .4, root, (x, y, lift(i)))
    for sx in (-1, 1):                                                         # deck bolts and an umbilical to every station
        for q in (-.14, .32):
            turned(bm, frame((x + sx * .30, y + q, .06), Z, Y), [(.030, 0), (.030, .018)], BRASS, 6)
        for k in range(3):
            turned(bm, frame((x + sx * (.60 + .03), y - .55 - k * .11, .30 + k * .10), sx * X, Z), [(.026, -.02), (.026, .012), (.014, .018)], BRASS, 6)
        rod(bm, (x + sx * .20, y - .42, .05), (x + sx * .20, y - .22, .05), .035, SOOT, 8)
bm = main
for v in high_.verts:
    v.co.z += RISE
finish(low_, "StationsFront", root)
finish(high_, "StationsBack", root)

# standing posts: chest-high padded rails to lean on when the ship hits something
STANDS = [(4.10, -2.12, 0), (-3.55, 1.25, 0)]
for n, (x, y, yaw) in enumerate(STANDS):
    pts = [Vector((x - .58, y + .30, 1.02)), Vector((x - .58, y - .32, 1.02)), Vector((x - .40, y - .50, 1.02)), Vector((x + .40, y - .50, 1.02)), Vector((x + .58, y - .32, 1.02)), Vector((x + .58, y + .30, 1.02))]
    for a, b in zip(pts, pts[1:]):
        rod(bm, a, b, .034, OX, 12)
    for p in pts:
        turned(bm, frame(p - Vector((0, 0, .03)), -Z, Y), [(.030, 0), (.026, .80), (.055, .93), (.055, .99)], ASH, 12)
        turned(bm, frame(p, Z, Y), [(.040, -.035), (.040, .035)], BRASS, 12)
    empty(f"Stand_{n + 1:02d}", .4, root, (x, y, 0))
    if n == 0:                                                                 # lookout: a low instrument table that keeps the slots clear
        block(bm, (x - .46, x + .46), (y - .86, y - .54), (.60, .72), SCORCH, .04)
        block(bm, (x - .10, x + .10), (y - .80, y - .60), (0, .62), ASH, .03)
        t = frame((x, y - .70, .72), Z, Y)
        screen(t, -.20, 0, .40, .22, 5)
        for u in (.12, .24, .36):
            turned(bm, t @ Matrix.Translation((u, 0, 0)), [(.032, 0), (.032, .02), (.022, .035)], BRASS, 12)
    else:                                                                      # caller: twelve lamps and twelve keys, one for each hearth
        t = frame((x, y - .74, .84), (0, .55, .84), (0, -.84, .55))
        block(bm, (x - .10, x + .10), (y - .92, y - .72), (0, .78), ASH, .03)
        plate(bm, t, 0, 0, 1.00, .42, .03, SCORCH, .02, base=-.08)
        for k in range(12):
            u, v = (k % 6 - 2.5) * .15, .09 - .18 * (k // 6)
            plate(bm, t, u, v + .035, .09, .035, .045, EMBER if k not in (3, 8) else WINDOW, .004, base=.02)
            plate(bm, t, u, v - .030, .09, .055, .055, BRASS, .008, base=.02)

# ---- the Forehand's place at the glass: a low padded rail between two posts, and a step worn bright
for a, b in ((-.95, 0), (0, .95)):
    rod(bm, (a, YF + .40, .80), (b, YF + .40, .80), .034, OX, 12)
for x in (-.95, 0, .95):
    turned(bm, frame((x, YF + .40, 0), Z, Y), [(.060, 0), (.060, .03), (.026, .06), (.026, .77), (.042, .77), (.042, .835)], [BRASS, BRASS, ASH, BRASS, BRASS], 12)
plate(bm, FL, 0, YF + .78, 1.9, .62, .020, ASH, .010, base=0)
for q in (-.24, 0, .24):
    plate(bm, FL, 0, YF + .78 + q, 1.75, .05, .026, BRASS, .003, base=0)
empty("Stand_03", .4, root, (0, YF + .74, .02))

# ---- side walls: armour boards (one lamp for every module on that flank), breaker cabinets, stowed gear
for s in (-1, 1):
    f = frame((s * W, 0, 0), -s * X, Z)
    u = lambda y, f=f: (f.inverted() @ Vector((0, y, 0))).x
    plate(bm, f, u(-.93), 1.02, 1.84, .84, .07, SCORCH, .03, base=0)
    for c in range(7):
        for r in range(3):
            if s > 0 and c < 2 and r:
                continue
            plate(bm, f, u(-.93 + (c - 3) * .245), 1.24 - r * .22, .20, .15, .10, EMBER if (c * 5 + r * 3 + (s > 0)) % 11 == 4 else IRON, .012, base=.05)
            plate(bm, f, u(-.93 + (c - 3) * .245), 1.24 - r * .22 - .055, .12, .012, .108, BRASS, .001, base=.06)
    for q in range(3):
        y = .55 + q * .62
        plate(bm, f, u(y), .80, .56, 1.40, .20, IRON if q != 1 else SCORCH, .05, base=0)
        for k in range(4):
            plate(bm, f, u(y), 1.24 - k * .13, .38, .05, .22, SOOT, .006, base=.1)
        plate(bm, f, u(y) + .18, .52, .05, .26, .26, BRASS, .012, base=.18)
        plate(bm, f, u(y), 1.40, .30, .035, .215, WINDOW if q == 1 else EMBER, .004, base=.1)
    rod(bm, (s * (W - .30), -1.80, .98 + .52), (s * (W - .30), -.08, 1.50), .024, BRASS, 8)
    for y in (-1.70, -.18):
        rod(bm, (s * (W - .30), y, 1.50), (s * W, y, 1.50), .018, BRASS, 8)

# ---- back wall: pressure door off to one side, hearth mark, damage lockers
DX = -1.75
for a, b in ((-W, DX - .72), (DX + .72, W)):
    block(bm, (a, b), (YB, YB + .14), (0, H), IRON, 0)
    block(bm, (a, b), (YB + .30, YB + .42), (0, H), IRON, 0)
block(bm, (DX - .74, DX + .74), (YB, YB + .42), (2.24, H), IRON, 0)
block(bm, (DX - .74, DX + .74), (YB - .02, YB + .44), (0, .03), BRASS, .008)
f = frame((0, YB, 0), -Y, Z)
sgn = 1 if (f.to_3x3() @ X).x > 0 else -1
for u, wd, v, ht in ((-.80, .16, 1.15, 2.36), (.80, .16, 1.15, 2.36), (0, 1.76, 2.34, .18)):
    plate(bm, f, sgn * DX + u, v, wd, ht, .08, OX, .03, base=0)
for q in (-1.08, 1.08):
    rail(bm, f, sgn * DX + q, 1.2, 1.3, True)
for i, (x, w) in enumerate(((.35, 1.1), (1.62, 1.1), (4.35, 1.3))):            # damage-control lockers
    plate(bm, f, sgn * x, 1.02, w, 1.80, .24, SCORCH, .05, base=0)
    for q in (-1, 1):
        plate(bm, f, sgn * x + q * w * .24, 1.02, w * .43, 1.60, .28, IRON if i != 1 else OX, .03, base=.1)
        plate(bm, f, sgn * x + q * .07, 1.02, .035, .34, .34, BRASS, .008, base=.24)
hm = frame((2.98, YB, 1.42), -Y, Z)                                            # the clans' open hearth, in plain brass
for u, v, w, h in ((0, -.27, .62, .09), (-.265, .02, .09, .54), (.265, .02, .09, .54), (0, .06, .10, .40)):
    plate(bm, hm, u, v, w, h, .05, BRASS, .015, base=0)
# ---- structure on show: riveted frames, ribbed ceiling coffers, conduits, hose reels and floor clamps
for s in (-1, 1):
    for y in (-1.98, .13, 2.45):
        for k in range(7):
            for q in (-.08, .08):
                turned(bm, frame((s * (W - .215 - .003 * k), y + q - (RAKE * (.22 + k * .19) if y < -1.9 else 0), .22 + k * .19), -s * X, Z), [(.022, 0), (.022, .014), (.012, .022)], BRASS, 6)
    for z in (1.70, 1.80, 1.90):
        rod(bm, (s * (W - .10 - (z - 1.55) * .70), YS, z), (s * (W - .10 - (z - 1.55) * .70), YB, z), .03, OX if z == 1.8 else SOOT, 8)
    for y in (-1.3, 1.2, 3.1):
        block(bm, (s * (W - .55), s * (W - .20)), (y - .10, y + .10), (1.64, 1.96), ASH, .02)
for y in [YF + .55 + i * .75 for i in range(10)]:                              # ceiling ribs carry the armour above
    if min(abs(y - q) for q in (-1.98, .13, 2.45)) > .25:
        k = min(W - .9, inside(y) - .05)
        block(bm, (-k, k), (y - .05, y + .05), (H - .13, H), SCORCH, .015)
for x in (-4.4, 4.4):
    for y in (-1.2, .9, 3.1):
        vent(bm, CE @ Matrix.Translation((x, y, 0)) @ Matrix.Scale(.30, 4), 0, 0, 4.2, 3.6, True)
finish(bm, "BridgeRoom", root)

bm = bmesh.new()                                                               # pressure door
m = frame((0, 0, 0), -Y, Z)
plate(bm, m, 0, 0, 1.52, 2.26, .06, SCORCH, .02, base=-.06)
plate(bm, m, 0, .12, 1.10, 1.70, .072, IRON, .02, base=0)
plate(bm, m, 0, .56, .36, .30, .080, WINDOW, .015, base=0)
for v in (-.95, .02):
    plate(bm, m, 0, v, 1.40, .10, .080, BRASS, .015, base=0)
door = finish(bm, "BridgeDoor", root)
SHUT = Vector((DX, YB + .22, 1.13))
door.location = SHUT
shutters = []
for i, (c_, normal, w_) in enumerate(bridge_ports()):                          # two armoured leaves for every port wait in the brow and the chin, outside the glass
    for leaf, sg, part in (("Upper", 1, .34), ("Lower", -1, .66)):             # the lower leaf is the long one: it rises to meet the short upper one
        bm = bmesh.new()
        tall = (PORT_Z1 - PORT_Z0 + .08) * part
        m = frame((0, 0, 0), normal, Z)
        plate(bm, m, 0, 0, w_ + .12, tall, .07, IRON, .02, base=0)
        for v in ((-.02, .19) if sg > 0 else (-.42, -.10, .22, .50)):
            plate(bm, m, 0, v, w_ - .06, .14, .115, SCORCH, .03, base=0)
        plate(bm, m, 0, -sg * (tall / 2 - .05), w_ + .06, .09, .13, OX, .02, base=0)
        for v in bm.verts:
            v.co.y -= RAKE * v.co.z
        ob = finish(bm, f"Shutter_{i + 1:02d}_{leaf}", root)
        z = PORT_Z1 + .04 - tall / 2 if sg > 0 else PORT_Z0 - .04 + tall / 2 - .005
        shut_ = Vector((c_.x, YO + c_.y - RAKE * z, z)) + normal * .06
        away_ = Vector((0, -RAKE, 1)) * sg * (tall + .02)
        ob.location = shut_ + away_
        shutters.append((ob, shut_, away_, abs(i - 3)))

for nm, xs, ys, zs in (("Floor", (-W, W), (YF - .5, YB + .4), (-.3, 0)), ("Ceiling", (-W, W), (YF, YB), (H - .1, H + .2)), ("WindowWall", (-4.1, 4.1), (YO - .2, YF - .1), (0, H)), ("WallPort", (W - .22, W + .1), (YS, YB), (0, H)),
                       ("BackRow", (-1.98, 4.18), (.34, 2.16), (0, RISE)), ("BackRowTread", (-1.98, 4.18), (2.16, 2.46), (0, RISE / 2)), ("GlassRail", (-1.0, 1.0), (YF + .36, YF + .44), (0, .84)),
                       ("WallStbd", (-W - .1, -W + .22), (YS, YB), (0, H)), ("BackA", (-W, DX - .72), (YB, YB + .42), (0, H)), ("BackB", (DX + .72, W), (YB - .26, YB + .42), (0, H))):
    helper_box("Collision_" + nm, xs, ys, zs, root)
for s, nm in ((1, "Port"), (-1, "Stbd")):
    helper_hull(f"Collision_Cheek_{nm}", [[room(p, s) + Vector((0, -RAKE * z, z)) for p in (IN[0], IN[1], OUTC[1], OUTC[0])] for z in (0, H)], root)
for i, (x, y) in enumerate(SEATS):
    helper_box(f"Collision_Seat_{i + 1:02d}", (x - .41, x + .41), (y - .25, y + .42), (lift(i), lift(i) + 1.2), root)
    helper_box(f"Collision_Console_{i + 1:02d}", (x - .62, x + .62), (y - .98, y - .40), (lift(i), lift(i) + .75), root)
for i, (x, y, _) in enumerate(STANDS):
    helper_box(f"Collision_Rail_{i + 1:02d}", (x - .6, x + .6), (y - .95, y - .48), (0, 1.05), root)
helper_box("Collision_BridgeDoor", (-.76, .76), (-.07, .07), (-1.13, 1.13), door)
empty("Ship_Origin", 1, root, (0, YO - rake_y(BRIDGE_FRONT), -BRIDGE_Z))
unwrap([o for o in root.children_recursive if o.type == "MESH"])
key(door, "location", ((1, SHUT), (31, SHUT + Vector((-1.50, 0, 0)))))
to_track(door, "BridgeDoor_Open")
for ob, shut_, away_, t in shutters:                                           # they slam from the middle outward, with a small bounce
    t *= 3
    key(ob, "location", ((1, shut_ + away_), (2 + t, shut_ + away_), (9 + t, shut_), (11 + t, shut_ + away_ * .035), (14 + t, shut_), (31, shut_)))
    to_track(ob, "Shutters_Close")
    ob.location = shut_ + away_                                                # at rest the shutters are open
moving = [root, *root.children_recursive]
solo(moving, {}, "BridgeDoor_Open", 1)
for ob in moving:
    if ob.animation_data:
        for t in ob.animation_data.nla_tracks:
            t.mute = False
export(root, "oathkeepers_anvil_bridge.glb")
REST = {ob: (ob.location.copy(), ob.rotation_euler.copy(), ob.scale.copy()) for ob in moving}
solo(moving, REST, "none", 1)

# ---------------------------------------------------------------- checks
print("WALKWAY CHECK front", round(SEATS[0][1] - .98 - (YF + .44), 2), "between rows", round(.34 - (SEATS[0][1] + .42), 2), "behind", round(YB - .28 - 2.46, 2), "m")
print("BUILD OK triangles", tri_count(root), "materials", len({m.name for o in root.children_recursive if o.type == "MESH" and not is_helper(o) for m in {o.data.materials[p.material_index] for p in o.data.polygons}}))

# ---------------------------------------------------------------- pictures: crew, and the home world outside
rig, pieces, (idle, greet, seated) = people.crew()


def crew_copy(clip_, frame_, loc, yaw=0, tone="red"):
    r = rig.copy()
    scene.collection.objects.link(r)
    r.location, r.rotation_euler.z = loc, yaw
    r.animation_data_create()
    for t in list(r.animation_data.nla_tracks):
        r.animation_data.nla_tracks.remove(t)
    r.animation_data.action, r.animation_data.action_slot = clip_
    for p in pieces:
        q = p.copy()
        q.parent = r
        scene.collection.objects.link(q)
        q.modifiers["Armature"].object = r
        tint([q], tone)
    return r


cast = [crew_copy(seated, 1, (x, y, lift(i)), tone=t) for i, ((x, y), t) in enumerate(zip(SEATS, ("rust", "iron", "red", "ochre", "rust", "iron")))]
cast += [crew_copy(idle, 1, (x, y, 0), tone=t) for (x, y, _), t in zip(STANDS, ("ochre", "red", "rust"))]
for o in [rig, *pieces]:
    o.hide_render = True
starfield()
had = set(scene.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "home-system", "bodies", "deephold.glb"))
world_ = [o for o in scene.objects if o not in had]
hub = empty("Outside", 1)
for o in world_:
    if o.parent is None:
        o.parent = hub
hub.location, hub.scale, hub.rotation_euler = (135, -300, -8), (112, 112, 112), (.3, .2, 2.4)
point_along(lamp("Sun", "SUN", 7, (1, .88, .72), angle=math.radians(1)), (.55, -.78, -.30))
for x in (-3.3, 0, 3.3):
    for y in (-1.3, 1.2):
        lamp("Lamp", "AREA", 120, (1, .74, .48), (x, y, H - .14), -Z, size=.7)
lamp("Bounce", "AREA", 110, (1, .72, .52), (0, 3.0, 2.2), (0, -1, -.45), size=2.5)
lamp("Front", "AREA", 90, (1, .80, .62), (0, -3.3, 2.3), (0, 1, -.35), size=3)
for s_ in (-1, 1):
    lamp("Side", "AREA", 60, (1, .74, .50), (s_ * 4.6, 0, 2.3), (s_, 0, -.7), size=2)
cam = camera_and_look()
cam.data.clip_start = .03
solo(moving, REST, "none", 1)
aim(cam, (-5.0, 3.3, 2.15), (.9, -2.6, .75))
cam.data.lens = 20
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "oathkeepers_anvil_bridge.blend"), compress=True)
for name, loc, target, lens in (("12_bridge_wide", (-5.0, 3.3, 2.15), (.9, -2.6, .75), 20), ("13_bridge_station", (1.75, -3.35, 1.50), (-.35, -1.35, .78), 26), ("14_bridge_view", (.55, -.15, 1.66), (-.1, -3.9, 1.30), 18),
                                ("x_back", (4.9, -3.3, 2.1), (-1.6, 3.4, .8), 20), ("x_shut", (.55, -.15, 1.66), (-.1, -3.9, 1.30), 18)):
    if name not in ONLY if ONLY else name.startswith("x_"):
        continue
    cam.data.lens = lens
    solo(moving, REST, "Shutters_Close" if name == "x_shut" else "none", 31)
    aim(cam, loc, target)
    shoot(OUT, name)
