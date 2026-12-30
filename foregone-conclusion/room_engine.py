"""The engine room, run inside build_rooms.py. Ship frames y +12 to +33, floor at z -8.2: a tall nave under the burning seam.

One spindle runs the length of the room. Four field coils, the lower halves of those seen in the open seam, hang round it
from the ceiling. The crew works on a lower deck beside it and a gallery at its shoulder.
"""
L0, L1, W, H = -10.4, 10.4, 8.4, 11.6                                          # length, half width, height
AT = Vector((0, 22.4, -8.2))                                                   # the room's origin in the ship
GZ, GW = 5.0, 2.7                                                              # gallery height and width
CZ, WELL = 5.75, 9.2                                                                       # height of the spindle's axis
SHOULDER = 8.2
CYS = [-6.3, -2.1, 2.1, 6.3]
SEC = [(W, 0), (W, SHOULDER), (W - 2.9, H), (0, H)]
bm = bmesh.new()
block(bm, (-W, W), (L0, L1), (-.25, 0), SOOT, 0)
for s in (-1, 1):
    skin(bm, [[Vector((s * x, y, z)) for x, z in (SEC[0], SEC[1], (W + .2, SHOULDER), (W + .2, 0))] for y in (L0, L1)], GRAPH)
    skin(bm, [[Vector((s * x, y, z)) for x, z in (SEC[1], SEC[2], (W - 2.8, H + .2), (W + .2, SHOULDER + .1))] for y in (L0, L1)], GRAPH)
block(bm, (-W + 2.9, W - 2.9), (L0, L1), (H, H + .2), GRAPH, 0)
for y, d in ((L0, -1), (L1, 1)):
    if d < 0:                                                                  # forward bulkhead has the door, at the lower deck
        for xs, zs in (((-W, -.75), (0, SHOULDER)), ((.75, W), (0, SHOULDER)), ((-.75, .75), (2.45, SHOULDER))):
            block(bm, xs, (y - .3, y), zs, GRAPH, 0)
    else:
        block(bm, (-W, W), (y, y + .3), (0, SHOULDER), GRAPH, 0)
    skin(bm, [[Vector((x, yy, z)) for x, z in ((-W, SHOULDER), (W, SHOULDER), (W - 2.9, H), (-W + 2.9, H))] for yy in (min(y, y + .3 * d), max(y, y + .3 * d))], GRAPH)
for y in (-8.4, -4.2, 0, 4.2, 8.4):                                            # frames: bent ribs, as under the wing cases outside
    for s in (-1, 1):
        for (a, b), w0, w1 in ((((W, 0), (W, SHOULDER)), .50, .42), (((W, SHOULDER), (W - 2.9, H)), .42, .5), (((W - 2.9, H), (1.2, H)), .5, .34)):
            p, q = Vector((s * a[0], y, a[1])), Vector((s * b[0], y, b[1]))
            n = (q - p).cross(Y).normalized()
            n = n if n.dot(Vector((0, y, 5)) - p) > 0 else -n
            skin(bm, [[p + Y * d - n * .05 for d in (-.22, .22)] + [p + Y * d + n * w0 for d in (.14, -.14)], [q + Y * d - n * .05 for d in (-.22, .22)] + [q + Y * d + n * w1 for d in (.14, -.14)]], SLATE)
for s in (-1, 1):                                                              # wall plating in long courses
    f = frame((s * W, 0, 0), -s * X, Z)
    for i in range(4):
        for z, h in ((1.15, 2.1), (3.35, 2.0), (7.0, 2.0)):
            plate(bm, f, (i - 1.5) * 4.2, z, 3.5, h, .07, (GRAPH, SLATE, INDIGO)[(i + int(z)) % 3 if z > 6 else i % 2], .05, base=0)
for i in range(8):                                                             # floor plates, two rows a side, leaving the pit open
    for x in (3.55, 6.4):
        for s in (-1, 1):
            plate(bm, frame((s * x, -9.1 + i * 2.6, 0), Z, Y), 0, 0, 2.7, 2.52, .03, SLATE if (i + (x > 5)) % 2 else GRAPH, .015, base=-.02)
for s in (-1, 1):
    plate(bm, frame((s * 2.05, 0, .0), Z, Y), 0, 0, .10, 19.4, .045, PALE, .004, base=-.02)
# lit service trench under the machine: heat goes down here
block(bm, (-1.9, 1.9), (-9.6, 9.6), (0, .03), SOOT, 0)
for i in range(25):
    block(bm, (-1.8, 1.8), (-9.4 + i * .78 - .13, -9.4 + i * .78 + .13), (.10, .22), STEEL, .02)
finish(bm, "Hall", root)

bm = bmesh.new()                                                               # ---- gallery, stairs and railings
for s in (-1, 1):
    x0, x1 = s * (W - GW), s * W
    block(bm, (x0, x1), (L0, L1), (GZ - .20, GZ), SLATE, .04)
    block(bm, (x0 - s * .02, x0 + s * .16), (L0, L1), (GZ - .42, GZ + .02), GRAPH, .04)
    plate(bm, frame((s * (W - GW + .08), 0, GZ - .42), -Z, Y), 0, 0, .10, 18, .04, WINDOW, .01, base=0)      # work light under its edge
    for y in (-8.4, -4.2, 0, 4.2, 8.4):                                        # brackets
        skin(bm, [[Vector((s * x, y + d, z)) for x, z in ((W - GW + .1, GZ - .2), (W - .1, GZ - .2), (W - .1, GZ - 1.7))] for d in (-.10, .10)], GRAPH)
    railing(bm, [(s * (W - GW + .06), L0 + .1), (s * (W - GW + .06), 6.0 if s > 0 else L1 - .1)], GZ)
    for i in range(16):
        plate(bm, frame((s * (W - GW / 2), -9.6 + i * 1.28, GZ), Z, Y), 0, 0, GW - .5, 1.2, .02, STEEL if i % 2 else GRAPH, .01, base=-.01)
for y in (L1 - 1.15,):                                                         # aft bridge joins the two galleries behind the machine
    block(bm, (-W + GW, W - GW), (y - .7, y + 1.1), (GZ - .2, GZ), SLATE, .04)
    railing(bm, [(-W + GW, y - .66), (W - GW - .1, y - .66)], GZ)
N = 20                                                                         # stairs up the port side, along the wall of the gallery
for i in range(N):
    z = GZ * (i + 1) / N
    y = 1.0 + i * .25
    block(bm, (4.55, 5.55), (y, y + .30), (z - .05, z), STEEL, .012)
    block(bm, (4.55, 5.55), (y - .005, y + .03), (z - .052, z + .004), PALE, 0)
for x in (4.50, 5.60):
    skin(bm, [[Vector((x + d, y, z)) for y, z in ((.8, -.02), (1.15, -.02), (6.2, GZ - .02), (6.2, GZ - .30), (5.8, GZ - .30))] for d in (-.035, .035)], SLATE)
    a, b = Vector((x, 1.1, 1.15)), Vector((x, 6.0, GZ + 1.1))
    rod(bm, a, b, .028, PALE, 8)
    for q in (0, .33, .66, 1):
        p = a.lerp(b, q)
        rod(bm, p, p - Z * 1.0, .02, STEEL, 6)
block(bm, (4.5, W - GW + .3), (6.0, 7.4), (GZ - .2, GZ), SLATE, .03)
railing(bm, [(4.5, 7.4), (4.5, 6.05)], GZ)
railing(bm, [(4.5, 7.4), (W - GW + .06, 7.4), (W - GW + .06, L1 - 1.85)], GZ)
finish(bm, "Gallery", root)

# ================================================================ the machine
bm = bmesh.new()
for y, d in ((L0 + .2, 1), (L1 - 2.35, -1)):                                   # end bearings: great graphite shoulders
    m = frame((0, y, CZ), d * Y, Z)
    turned(bm, m, [(2.3, -.2), (2.3, .5), (1.9, .9), (1.25, 1.1), (1.05, 1.6)], [SLATE, STEEL, GRAPH, STEEL], 28)
    for a in range(8):
        plate(bm, m @ Matrix.Rotation(a * math.pi / 4, 4, "Z") @ frame((2.25, 0, .15), X, Z), 0, 0, .5, .6, .22, VIOLET, .06)
for y in (-8.2, -4.2, 0, 4.2, 7.4):                                            # legs straddle the trench and carry the spindle
    for s in (-1, 1):
        for p, q, w0, w1 in (((1.75, .0), (1.25, 2.6), .36, .30), ((1.25, 2.6), (.62, CZ - 1.55), .30, .34)):
            skin(bm, [[Vector((s * (p[0] + a), y + b, p[1])) for a, b in ((-w0, -.26), (w0, -.26), (w0, .26), (-w0, .26))], [Vector((s * (q[0] + a), y + b, q[1])) for a, b in ((-w1, -.22), (w1, -.22), (w1, .22), (-w1, .22))]], SLATE)
        turned(bm, frame((s * 1.25, y - .32, 2.6), Y, Z), [(.34, 0), (.34, .64)], STEEL, 14)
    turned(bm, frame((0, y - .34, CZ), Y, Z), [(1.62, 0), (1.72, .1), (1.72, .58), (1.62, .68)], [STEEL, SLATE, STEEL], 32)
for y in CYS:                                                                  # hangers: the coils' yokes, coming down from the seam
    for s in (-1, 1):
        for a, b in ((Vector((s * 3.5, y, H)), Vector((s * 3.2, y, CZ + 1.7))),):
            skin(bm, [[p + Vector((x, yy, 0)) for x, yy in ((-.42, -.7), (.42, -.7), (.42, .7), (-.42, .7))] for p in (a, b)], GRAPH)
        for q in (-.42, .42):
            bent(bm, [(s * 4.1, y + q, H), (s * 4.1, y + q, CZ + 2.0), (s * 3.4, y + q, CZ + .9)], .10, VIOLET if q > 0 else STEEL, 10)
block(bm, (-2.75, 2.75), (L0, L1), (WELL, H), GRAPH, .3)                        # the well: the lower halves of the ship's own coils turn inside this casing
for y in range(-10, 11, 2):
    block(bm, (-2.95, 2.95), (y - .16, y + .16), (WELL - .12, H), SLATE, .05)
for y in (-8.4, -4.2, 0, 4.2, 8.4):                                            # the seam's light comes through between the coils
    plate(bm, frame((0, y, WELL), -Z, Y), 0, 0, 2.6, 1.5, .10, GLOW, .06, base=0)
finish(bm, "MachineFrame", root)

def open_ring(b):
    """Turned solids come with end caps; a ring round a shaft needs a bore instead."""
    caps = [f for f in b.faces if len(f.verts) == 40]
    pairs = [caps[i:i + 2] for i in range(0, len(caps), 2)]
    for p, q in pairs:
        v0, v1 = list(p.verts), list(q.verts)
        mi = p.material_index
        near = [min(v1, key=lambda w: (Vector((w.co.x, w.co.z)) - Vector((v.co.x, v.co.z))).length) for v in v0]
        bmesh.ops.delete(b, geom=[p, q], context="FACES_ONLY")
        for i in range(40):
            f = b.faces.new((v0[i], near[i], near[(i + 1) % 40], v0[(i + 1) % 40]))
            f.material_index = mi
    bmesh.ops.recalc_face_normals(b, faces=b.faces)


rotor = bmesh.new()                                                            # the spindle: two lacquered half shells with the light between them
m = frame((0, 0, 0), Y, Z)
ys = [-8.3, -6.6, -4.2, -2, 0, 2, 4.2, 6.2, 7.1]
turned(rotor, m, [(.62, y) for y in (-8.6, 7.5)], CORE, 20)
for k in range(3):
    r = m @ Matrix.Rotation(k * 2 * math.pi / 3, 4, "Z")
    for a0, a1 in ((-8.0, -4.65), (-3.75, -.45), (.45, 3.75), (4.65, 7.0)):
        lps = []
        for q, g in ((a0, .86), (a0 + .25, 1.12), ((a0 + a1) / 2, 1.24), (a1 - .25, 1.12), (a1, .86)):
            an = [math.radians(-50 + 100 * i / 8) for i in range(9)]
            lps.append([r @ Vector((g * math.sin(t), g * math.cos(t), q)) for t in an] + [r @ Vector(((g - .16) * math.sin(t), (g - .16) * math.cos(t), q)) for t in an[::-1]])
        skin(rotor, lps, (SHELL, INDIGO, VIOLET)[k], smooth=True)
spindle = part(rotor, "Spindle")
spindle.location = (0, 0, CZ)
coils = []
for i, y in enumerate(CYS):                                                    # field coils round the spindle, same build as those outside
    c = bmesh.new()
    turned(c, m, [(2.10, -.62), (2.75, -.78), (2.95, -.5), (2.95, .5), (2.75, .78), (2.10, .62), (1.95, .3), (1.95, -.3)], [GRAPH, STEEL, SLATE, STEEL, GRAPH, SOOT, SOOT], 40, caps=(SOOT, SOOT))
    open_ring(c)
    for k in range(12):
        plate(c, m @ Matrix.Rotation(k * math.pi / 6, 4, "Z") @ frame((2.95, 0, 0), X, Z), 0, 0, .60, .82, .14, VIOLET if k % 3 else STEEL, .04)
        plate(c, m @ Matrix.Rotation((k + .5) * math.pi / 6, 4, "Z") @ frame((2.95, 0, 0), X, Z), 0, 0, .20, .86, .10, CORE, .02)
    o = part(c, f"RoomCoil_{i + 1:02d}")
    o.location = (0, y, CZ)
    coils.append(o)
glows = []
for i, y in enumerate(CYS):
    g = bmesh.new()
    for q in (-1, 1):
        turned(g, frame((0, q * .70, 0), q * Y, Z), [(2.62, 0), (2.62, .10), (2.22, .10), (2.22, 0)], CORE, 40)
    open_ring(g)
    o = part(g, f"CoreGlow_{i + 1:02d}")
    o.location = (0, y, CZ)
    glows.append(o)

# ---------------------------------------------------------------- where heat, power and coolant go
bm = bmesh.new()
for s in (-1, 1):
    for k, (z, r, mt) in enumerate(((3.9, .22, VIOLET), (3.35, .15, STEEL), (3.0, .15, STEEL))):
        bent(bm, [(s * (W - .55), L0 + .1, z), (s * (W - .55), L1 - .1, z)], r, mt, 12)
    for y in CYS:                                                              # feeders from the wall mains to each coil's foot
        bent(bm, [(s * (W - .55), y + 1.4, 3.9), (s * 3.6, y + 1.4, 3.9), (s * 2.3, y + 1.0, CZ - 2.2)], .15, VIOLET, 12)
        turned(bm, frame((s * 4.6, y + 1.4, 3.9), s * X, Z), [(.24, -.15), (.24, .15)], STEEL, 12)
    for i in range(4):                                                         # heat exchangers: glowing fins behind the gallery
        f = frame((s * W, (i - 1.5) * 4.2, 6.6), -s * X, Z)
        plate(bm, f, 0, 0, 2.6, 1.7, .22, GRAPH, .06, base=0)
        plate(bm, f, 0, 0, 2.3, 1.4, .24, GLOW, .02, base=0)
        for q in range(9):
            plate(bm, f, (q - 4) * .27, 0, .12, 1.5, .42, STEEL, .02, base=0)
for y in (-9.0, 9.0):
    for s in (-1, 1):                                                          # risers up to the radiators in the open seam
        bent(bm, [(s * (W - .6), y, 0), (s * (W - .6), y, SHOULDER - .4), (s * (W - 3.2), y, H)], .24, STEEL, 12)
        for z in (1.5, 4.0, 6.8):
            turned(bm, frame((s * (W - .6), y, z), Z, Y), [(.34, -.09), (.34, .09)], PALE if z == 4.0 else SLATE, 14)
finish(bm, "Pipework", root)

# ---------------------------------------------------------------- where people work
bm = bmesh.new()
st = Matrix.Translation((-3.9, -7.6, 0))                                        # control station: three faces turned to the machine
for x, y, yaw in ((-4.9, -6.7, 60), (-4.9, -4.7, 90), (-4.9, -2.7, 120)):
    m = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    skin(bm, [[m @ Vector((sx * w, yy, z)) for sx, yy in ((-1, -.22), (1, -.22), (1, .20), (-1, .20))] for z, w in ((0, .80), (.12, .74), (.84, .74), (.94, .86))], [SLATE, GRAPH, SLATE])
    t = m @ frame((0, 0, 1.0), (0, .34, .94), Vector((0, -.94, .34)))
    plate(bm, t, 0, 0, 1.7, .52, .05, SLATE, .03, base=-.05)
    for i in range(11):
        for j in range(3):
            plate(bm, t, (i - 5) * .125, -.16 + j * .085, .085, .055, .07, PALE if (i * 2 + j) % 9 == 0 else VIOLET if j == 1 else STEEL, .012, base=0)
    screen(bm, m @ frame((0, -.24, 1.38), (0, 1, .1), Vector((0, -.1, 1))), 1.5, .48, x + yaw, 7)
    for q in (-.7, .7):
        rod(bm, m @ Vector((q, -.22, .9)), m @ Vector((q, -.24, 1.2)), .03, STEEL, 8)
f = frame((-W, 0, 0), X, Z)                                                     # tool wall: outlines painted so a missing tool shows
ux = lambda y: (f.inverted() @ Vector((-W, y, 0))).x
for y in (3.4, 6.6):
    plate(bm, f, ux(y), 1.45, 2.4, 1.7, .10, SLATE, .04, base=0)
    for i in range(6):
        u = ux(y) + (i - 2.5) * .37
        plate(bm, f, u, 1.52, .26, 1.1, .105, SOOT, .01, base=0)
        if (i, y) != (3, 3.4):
            plate(bm, f, u, 1.40, .07, .62 + .1 * (i % 3), .15, STEEL, .015, base=.10)
            plate(bm, f, u, 1.80 + .05 * (i % 3), .17, .13 + .05 * (i % 2), .16, (VIOLET, PALE, STEEL)[i % 3], .02, base=.10)
block(bm, (-W + .1, -W + 1.0), (2.2, 7.8), (.82, .90), STEEL, .02)              # bench with a vice and a part being mended
for y in (2.4, 5.0, 7.6):
    block(bm, (-W + .15, -W + .9), (y - .06, y + .06), (0, .83), SLATE, .02)
block(bm, (-W + .3, -W + .75), (4.0, 4.4), (.90, 1.14), GRAPH, .04)
turned(bm, frame((-W + .55, 5.9, .90), Z, Y), [(.24, 0), (.27, .05), (.27, .2), (.15, .24), (.15, .4)], [STEEL, SLATE, STEEL, VIOLET], 20)
for i in range(3):                                                             # spare coil segments in a rack on the starboard side aft
    m = frame((-6.0 + i * .001, 8.6 + i * .42, 0), Y, Z)
    turned(bm, frame((-5.6, 8.4 + i * .5, 1.02), Y, Z), [(.95, -.12), (1.0, 0), (.95, .12)], [SLATE, STEEL], 28)
    turned(bm, frame((-5.6, 8.4 + i * .5 - .13, 1.02), -Y, Z), [(.62, 0), (.62, .02)], VIOLET if i else CORE, 24) if i < 1 else None
block(bm, (-6.6, -4.6), (8.1, 9.7), (0, .16), SLATE, .04)
for x in (-6.55, -4.65):
    for y in (8.2, 9.6):
        rod(bm, (x, y, .1), (x, y, 1.5), .035, PALE, 8)
for y, z in ((-8.2, .45), (-7.1, .45), (-7.65, 1.33)):                          # sealed crates, to port, clear of the stairs
    block(bm, (W - 1.25, W - .3), (y - .5, y + .5), (z - .42, z + .42), VIOLET if z > 1 else SLATE, .06)
finish(bm, "Workplaces", root)

# hand shutdown: two levers, far enough apart that two people must agree
bm = bmesh.new()
levers = []
for s in (-1, 1):
    m = Matrix.Translation((s * 2.75, -9.35, 0))
    skin(bm, [[m @ Vector((sx * w, sy * w, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, w in ((0, .30), (.1, .26), (.95, .20), (1.05, .28))], [SLATE, GRAPH, STEEL])
    for i in range(4):
        plate(bm, frame((s * 2.75, -9.35 + .23, .30 + i * .16), Y, Z), 0, 0, .34, .06, .03, PALE, .004, base=-.03)
    l = bmesh.new()
    rod(l, (s * 2.75 - .13, -9.35, 1.08), (s * 2.75 - .13, -9.35, 1.62), .025, STEEL, 8)
    rod(l, (s * 2.75 + .13, -9.35, 1.08), (s * 2.75 + .13, -9.35, 1.62), .025, STEEL, 8)
    rod(l, (s * 2.75 - .20, -9.35, 1.62), (s * 2.75 + .20, -9.35, 1.62), .04, PALE, 12)
    levers.append(part(l, f"ShutdownLever_{1 if s < 0 else 2:02d}", (s * 2.75, -9.35, 1.08)))
finish(bm, "ShutdownPedestals", root)

# lights and alarms that the clips move
bm = bmesh.new()
for y in (-6.3, -2.1, 2.1, 6.3):
    for s in (-1, 1):
        plate(bm, frame((s * (W - 1.45), y, SHOULDER + 1.7), (-s * .76, 0, -.65), Y), 0, 0, .22, 2.4, .18, WINDOW, .03, base=0)
finish(bm, "RoomLights", root)
warn = []
for i, (x, y, z) in enumerate(((-3.6, L0 + .08, 3.6), (3.6, L0 + .08, 3.6), (-3.6, L1 - .08, 7.0), (3.6, L1 - .08, 7.0))):
    n = Y if y < 0 else -Y
    b2 = bmesh.new()
    turned(b2, frame((x, y, z), n, Z), [(.34, 0), (.34, .10), (.26, .14)], SLATE, 20)
    finish(b2, f"AlarmHousing_{i + 1:02d}", root)
    b2 = bmesh.new()
    turned(b2, frame((0, 0, 0), n, Z), [(.24, 0), (.24, .02), (.10, .12)], RED, 6)
    plate(b2, frame((0, 0, 0), n, Z), 0, 0, .10, .58, .06, RED, .02, base=0)
    o = part(b2, f"AlarmLight_{i + 1:02d}")
    o.location = Vector((x, y, z)) + n * .13
    warn.append(o)
fins = []
for i, y in enumerate((-4.2, 0, 4.2)):                                         # damper vanes above the machine: closed at rest, thrown open to dump heat
    for s in (-1, 1):
        b2 = bmesh.new()
        plate(b2, frame((0, 0, 0), Z, Y), -s * .55, 0, 1.1, 1.7, .08, INDIGO, .03, base=-.04)
        plate(b2, frame((0, 0, 0), -Z, Y), s * .55 * 1, 0, .7, 1.3, .06, GLOW, .02, base=0)
        o = part(b2, f"Damper_{i * 2 + (1 if s > 0 else 2):02d}")
        o.location = (s * 1.35, y, WELL - .32)
        fins.append((o, s))
b2 = bmesh.new()
df = frame((0, L0 - .15, 0), Y, Z)
plate(b2, df, 0, 1.22, 1.48, 2.46, .06, GRAPH, .04, base=-.06)
plate(b2, df, 0, .75, 1.0, .85, .09, INDIGO, .04, base=0)
plate(b2, df, 0, 1.78, .3, .3, .09, WINDOW, .03, base=0)
door = finish(b2, "Door", root)
bm = bmesh.new()
for u in (-.88, .88):
    plate(bm, frame((0, L0, 0), Y, Z), u, 1.28, .26, 2.56, .12, SLATE, .04, base=0)
plate(bm, frame((0, L0, 0), Y, Z), 0, 2.60, 2.02, .26, .12, SLATE, .04, base=0)
finish(bm, "DoorFrame", root)

# ---------------------------------------------------------------- marks, collision
empty("Entry_01", .5, root, (0, L0 + .5, 0), (0, 0, math.pi))
for i, (p, a) in enumerate((((-4.0, -4.7, 0), 90), ((-2.75, -8.75, 0), 0), ((2.75, -8.75, 0), 0), ((-6.9, 4.2, 0), -90), ((-6.9, 0, GZ), 90))):
    empty(f"Interact_{i + 1:02d}", .4, root, p, (0, 0, math.radians(a)))
empty("Ship_Origin", 2, root, -AT)
B = helper_box
B("Collision_Well", (-2.95, 2.95), (L0, L1), (WELL - .1, H), root)
B("Collision_Floor", (-W, W), (L0, L1), (-.3, 0), root)
for s, n in ((-1, "Stbd"), (1, "Port")):
    B("Collision_Wall" + n, (s * W, s * (W + .3)), (L0, L1), (0, SHOULDER), root)
    helper_hull("Collision_Slope" + n, [[Vector((s * x, y, z)) for x, z in (SEC[1], SEC[2], (W, H))] for y in (L0, L1)], root)
    B("Collision_Gallery" + n, (s * (W - GW), s * W), (L0, L1), (GZ - .25, GZ), root)
B("Collision_Ceiling", (-W, W), (L0, L1), (H, H + .3), root)
B("Collision_AftGallery", (-W + GW, W - GW), (L1 - 1.85, L1), (GZ - .2, GZ), root)
B("Collision_Aft", (-W, W), (L1, L1 + .3), (0, H), root)
B("Collision_ForeL", (-W, -.75), (L0 - .3, L0), (0, H), root)
B("Collision_ForeR", (.75, W), (L0 - .3, L0), (0, H), root)
B("Collision_ForeTop", (-.75, .75), (L0 - .3, L0), (2.45, H), root)
B("Collision_Machine", (-2.0, 2.0), (-8.7, 8.0), (0, CZ + 1.5), root)
helper_hull("Collision_Stairs", [[Vector((x, y, z)) for y, z in ((.95, 0), (6.05, GZ), (6.05, GZ - .3), (1.4, 0))] for x in (4.5, 5.6)], root)
B("Collision_Landing", (4.5, 6.0), (6.0, 7.4), (GZ - .2, GZ), root)
B("Collision_Controls", (-5.6, -4.3), (-7.5, -1.9), (0, 1.3), root)
B("Collision_Bench", (-W, -W + 1.0), (2.2, 7.8), (0, .9), root)
B("Collision_Rack", (-6.7, -4.5), (8.0, 9.8), (0, 2.1), root)
B("Collision_Crates", (W - 1.3, W), (-8.7, -6.6), (0, 1.8), root)
for i, s in enumerate((-1, 1)):
    B(f"Collision_Pedestal_{i + 1:02d}", (s * 2.75 - .3, s * 2.75 + .3), (-9.65, -9.05), (0, 1.1), root)
B("Collision_Door", (-.75, .75), (-.1, .1), (0, 2.45), door).location = (0, L0 - .15, 0)
B("Collision_RailPort", (W - GW, W - GW + .1), (L0, 6.0), (GZ, GZ + 1.05), root)
B("Collision_RailStbd", (-W + GW - .1, -W + GW), (L0, L1 - 1.85), (GZ, GZ + 1.05), root)

# ---------------------------------------------------------------- clips
bpy.context.view_layer.update()
T = 2 * math.pi
key(spindle, "rotation_euler", [(1, (0, 0, 0)), (61, (0, T / 4, 0)), (121, (0, T / 2, 0)), (181, (0, T * .75, 0)), (241, (0, T, 0))])
to_track(spindle, "Core_Idle", "LINEAR")
for i, g in enumerate(glows):
    f = i * 15
    key(g, "scale", [(1, (.97, 1, .97)), (31 + f, (.97, 1, .97)), (61 + f, (1.02, 1.12, 1.02)), (91 + f, (.97, 1, .97)), (241, (.97, 1, .97))])
    to_track(g, "Core_Idle")
key(spindle, "rotation_euler", [(1, (0, 0, 0)), (30, (0, T * .2, 0)), (60, (0, T, 0)), (90, (0, T * 2.6, 0)), (120, (0, T * 5, 0))])
to_track(spindle, "Core_Charge")
for i, g in enumerate(glows):
    key(g, "scale", [(1, (.97, 1, .97)), (10 + i * 18, (.97, 1, .97)), (24 + i * 18, (1.06, 1.35, 1.06)), (100, (1.03, 1.2, 1.03)), (112, (1.10, 1.55, 1.10)), (120, (1.08, 1.5, 1.08))])
    to_track(g, "Core_Charge")
for i, c in enumerate(coils):
    key(c, "rotation_euler", [(1, (0, 0, 0)), (120, (0, T / 2 * (1 if i % 2 else -1), 0))])
    to_track(c, "Core_Charge")
for l in levers:
    key(l, "rotation_euler", [(1, (0, 0, 0)), (14, (math.radians(-62), 0, 0)), (90, (math.radians(-62), 0, 0))])
    to_track(l, "Core_Shutdown")
key(spindle, "rotation_euler", [(1, (0, 0, 0)), (14, (0, T * .12, 0)), (50, (0, T * .30, 0)), (90, (0, T * .36, 0))])
to_track(spindle, "Core_Shutdown")
for i, g in enumerate(glows):
    key(g, "scale", [(1, (.97, 1, .97)), (18 + i * 14, (.97, 1, .97)), (30 + i * 14, (.80, .05, .80)), (90, (.80, .05, .80))])
    to_track(g, "Core_Shutdown")
for i, o in enumerate(warn):
    n = 1 if o.location.y < 0 else -1
    key(o, "rotation_euler", [(1, (0, 0, 0)), (16, (0, T / 4 * n, 0)), (31, (0, T / 2 * n, 0)), (46, (0, T * .75 * n, 0)), (61, (0, T * n, 0))])
    key(o, "scale", [(1, (1, 1, 1)), (16, (1.5, 1.5, 1.5)), (31, (1, 1, 1)), (46, (1.5, 1.5, 1.5)), (61, (1, 1, 1))])
    to_track(o, "Core_Breach_Warning", "LINEAR")
for o, s in fins:
    a = o.rotation_euler.copy()
    key(o, "rotation_euler", [(1, (0, 0, 0)), (12, (0, s * math.radians(-62), 0)), (50, (0, s * math.radians(-62), 0)), (61, (0, 0, 0))])
    to_track(o, "Core_Breach_Warning")
for i, g in enumerate(glows):
    key(g, "scale", [(1, (.97, 1, .97)), (9, (1.08, 1.6, 1.08)), (16, (.92, .7, .92)), (24, (1.1, 1.7, 1.1)), (38, (.94, .8, .94)), (47, (1.1, 1.7, 1.1)), (61, (.97, 1, .97))])
    to_track(g, "Core_Breach_Warning")
key(door, "location", [(1, (0, 0, 0)), (24, (1.55, 0, 0))])
to_track(door, "Door_Open")
objs = list(root.children_recursive)
solids = trees([o for o in objs if o.type == "MESH" and not is_helper(o) and o.name != "Hall"])
person_check({"entry": (0, L0 + .5, 0), "controls": (-4.0, -4.7, 0), "lever 1": (-2.75, -8.75, 0), "lever 2": (2.75, -8.75, 0), "bench": (-6.9, 4.2, 0), "gallery": (-6.9, 0, GZ), "foot of stairs": (5.05, .5, 0),
              "top of stairs": (5.05, 6.7, GZ), "aft bridge": (0, L1 - 1.0, GZ), "port walk": (6.6, -2, 0)}, solids)
# fit: every corner of the room inside the keel
bad = [(x, y, z) for y in (L0, L1) for x, z in ((W, .0), (W, SHOULDER), (W - 2.9, H)) if (lambda k, p: abs(p.x) > k[0] - .2 or p.z > k[2] + .1 or p.z < k[1] + .1)(keel(y + AT.y), Vector((x, y, z)) + AT)]
print("FIT CHECK", bad or "inside the keel")
lamps = [("AREA", 420, (1, .76, .52), dict(loc=(s * 5.2, y, 9.6), toward=(-s * .35, 0, -1), size=2.0)) for s in (-1, 1) for y in (-6, 0, 6)]
lamps += [("POINT", 160, SIGNAL, dict(loc=(0, y, CZ + 3.6), shadow_soft_size=1.0)) for y in (-4.2, 0, 4.2)] + [("POINT", 120, SIGNAL, dict(loc=(0, y, 1.6), shadow_soft_size=1.0)) for y in (-5, 0, 5)]
lamps += [("AREA", 90, (1, .78, .55), dict(loc=(s * 7.0, y, GZ - .5), toward=(0, 0, -1), size=1.6)) for s in (-1, 1) for y in (-6, 0, 6)]
lamps += [("POINT", 520, (.80, .82, 1), dict(loc=(s * 5.8, y, z), shadow_soft_size=2, use_shadow=False)) for s in (-1, 1) for y in (-6.5, 0, 6.5) for z in (2.6, 8.0)]     # soft fill, for the pictures only
end(objs, "foregone_conclusion_engine_room", (("62_engine_room", (6.9, -9.6, 6.9), (-1.2, 1.5, 4.0), 17, ("Core_Idle",), 60), ("63_engine_core", (-4.0, -9.6, 2.0), (.3, -1.5, 6.4), 17, ("Core_Charge",), 112),
                                              ("x_eng_floor", (-6.6, 9.6, 1.9), (0, -3, 3.6), 17, ("Core_Idle",), 60), ("x_eng_warn", (7.2, 7.2, 6.8), (-2, -3, 3.2), 17, ("Core_Breach_Warning",), 16)), lamps)
