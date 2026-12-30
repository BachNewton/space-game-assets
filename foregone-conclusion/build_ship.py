"""Builds the Foregone Conclusion, assault ship of the Provident Mandate.

Run:  python ..\\tools\\run_blender.py build_ship.py   optional: --only 1_hero,3_side (or none)  --out DIR  --draft  --quick

Writes foregone_conclusion.blend, foregone_conclusion.glb and the ship's renders. Metres, bow -Y, port +X.
Parts to hide when a room is loaded: Bridge* and Helper_BridgeDummy with the bridge, AirlockPlug_01/02 with an airlock interior.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hull import *  # noqa: E402,F403

ONLY, OUT = options(sys.argv)
QUICK = "--quick" in sys.argv
SIDES = ((1, "Port"), (-1, "Stbd"))
scene = start()
root = empty("ForegoneConclusion", 10)

marks = {k: [] for k in ("RCS", "Main", "FTL", "Muzzle", "Launcher", "Tractor", "Grab")}
FIELD, GLASS = field_texture(), bay_glass()


def pivoted(bm, name, at, parent=root):
    """finish() with the part's own pivot at a point."""
    at = Vector(at)
    bmesh.ops.translate(bm, verts=bm.verts, vec=-at)
    ob = finish(bm, name, parent)
    ob.location = at
    return ob


def run(bm, points, r, mat, seg=6):
    for a, b in zip(points, points[1:]):
        rod(bm, a, b, r, mat, seg)


def seal(bm, fr, u, v, k=1.0):
    """The Mandate's mark: a closed order. A square bracket, and the line inside it nobody has read."""
    for x, y, w, h in ((-.5, 0, .14, 1.14), (.5, 0, .14, 1.14), (0, -.5, 1.0, .14), (0, .06, .46, .14)):
        plate(bm, fr, u + x * k, v + y * k, w * k, h * k, .10, PALE, .01, base=0)


# ================================================================ wing cases, each on its hinge
CASE = {}
for s, tag in SIDES:
    bm = bmesh.new()
    strip(bm, s, 2, (.10, .24, .38, .55, .70, .84), (.52,), paint=lambda i, j: VIOLET if j else (INDIGO if i != 3 else SHELL), rows=8)
    strip(bm, s, 1, (.07, .20, .36, .50, .68, .85), (.55,), paint=lambda i, j: INDIGO if (i, j) in ((1, 1), (4, 1), (5, 0)) else SHELL)
    strip(bm, s, 0, (.06, .22, .33, .52, .66, .86), (), paint=lambda i, j: INDIGO if i in (0, 6) else SHELL)
    for q in (.16, .30, .46, .60, .74, .88):                                   # ribs under the case, tied to the hinge
        vs = (.06, .2, .36, .5, .64, .8, .94)
        for a, b in zip(vs, vs[1:]):
            skin(bm, [[case(s, u, a, -1.0), case(s, u, b, -1.0), case(s, u, b, -1.7), case(s, u, a, -1.7)] for u in (q - .005, q + .005)], SLATE)
    for u in (.20, .37, .54):                                                  # hinge knuckles on the flank
        fr = case_frame(s, u, .80, 0)
        plate(bm, fr, 0, 0, 1.9, 3.6, .34, GRAPH, .2)
        plate(bm, fr, 0, 0, .8, 2.6, .62, SLATE, .2, base=0)
        for q in (-1.4, 1.4):
            turned(bm, fr @ Matrix.Translation((0, q, .3)), [(.24, 0), (.24, .12), (.16, .16)], STEEL, 8)
    for u, v in ((.30, .15), (.62, .15), (.42, .40), (.80, .40), (.30, .66), (.66, .66)):      # shield nodes, flush with the plate
        shield_emitter(bm, case_frame(s, u, v, 1.15 if v < .25 else .55 if v < .5 else 0), .62)
    for u, v, skip in ((.215, .60, ()), (.90, .60, ())):
        fr = case_frame(s, u, v)
        blocked = [a for a in range(4) if (a == 3 and u < .5) or (a == 1 and u > .5)]      # no jet along the plate toward the fat of the case
        rcs(bm, fr, 0, 0, 1.05, marks["RCS"], blocked)
    plate(bm, case_frame(s, .445, .11, 1.15), 0, 0, 1.1, 5.2, .05, PALE, .02)      # hull tally: one bar for each ship of the pack
    for i in range(5):
        plate(bm, case_frame(s, .47 + .012 * i, .37, .55), 0, 0, 1.7, .34, .05, PALE if i < 4 else CORE, .02)
    running_light(bm, case_frame(s, .30, .74, 0), 0, 0, RED if s > 0 else GREEN)
    running_light(bm, case_frame(s, .985, .75, 0), 0, 0, WINDOW)
    CASE[s] = pivoted(bm, "Case" + tag, (s * HINGE[0], 4, HINGE[1]))

# ================================================================ keel
bm = bmesh.new()
skin(bm, [keel_loop(y) for y in (-42, -37, -31, -24, -17, -10.5)], GRAPH, caps=(SLATE, None))
skin(bm, [keel_loop(y) for y in (10.5, 17, 24, 30, 38, 45, 51)], GRAPH)
BX0, BX1, BY, BZ0, BZ1 = BAY["x0"], BAY["x1"], BAY["y"], BAY["z0"], BAY["z1"]   # the bay section, built round its opening
hw, z0, _ = keel(0)
z1 = 8.2
sect = lambda pts: skin(bm, [[Vector((x, y, z)) for x, z in pts] for y in (-10.6, 10.6)], GRAPH)
sect(((-hw, BZ1), (hw, BZ1), (hw, z1 - CUTT), (hw - CUTT, z1), (-hw + CUTT, z1), (-hw, z1 - CUTT)))
sect(((-hw + CUTB, z0), (hw - CUTB, z0), (hw, z0 + CUTB), (hw, BZ0), (-hw, BZ0), (-hw, z0 + CUTB)))
sect(((-hw, BZ0), (BX0 - .3, BZ0), (BX0 - .3, BZ1), (-hw, BZ1)))
for a, b in ((-10.6, -BY), (BY, 10.6)):
    block(bm, (BX0 - .3, hw), (a, b), (BZ0, BZ1), GRAPH, 0)
hull = finish(bm, "Keel", root)
cut = bmesh.new()                                                              # hollow out both airlocks and their corridors
for s in (1, -1):
    sf = side(s, AIRLOCK_Y, AIRLOCK_Z + 1.1)                                   # square to the skin, which tapers here
    for us, vs, ws in (((-1.95, 1.95), (-1.22, 1.52), (-9.42, -.72)), ((-.64, .64), (-1.1, 1.1), (-1, 1))):
        had = set(cut.verts)
        block(cut, us, vs, ws, GRAPH, 0)
        bmesh.ops.transform(cut, matrix=sf, verts=[v for v in cut.verts if v not in had])
cutter = finish(cut, "tmp_cut", None)
mod = hull.modifiers.new("Locks", "BOOLEAN")
mod.object, mod.operation, mod.solver, mod.use_self = cutter, "DIFFERENCE", "EXACT", True
bpy.context.view_layer.update()
cutme = bpy.data.meshes.new_from_object(hull.evaluated_get(bpy.context.evaluated_depsgraph_get()))
hull.modifiers.clear()
hull.data = cutme
bpy.data.objects.remove(cutter)
hull.data.set_sharp_from_angle(angle=math.radians(28))
print("KEEL faces", len(hull.data.polygons), [m.name for m in hull.data.materials])

# ---------------------------------------------------------------- armour, frames and hatches on the keel
bm = bmesh.new()
clear = [(s, PORT_Y, PORT_Z, 2.3, 2.3) for s in (1, -1)] + [(s, AIRLOCK_Y, AIRLOCK_Z + 1.1, 1.5, 1.9) for s in (1, -1)] + [(s, y, z, 1.65, 1.65) for s, y, z in PODS]
r_ = random.Random(5)
for s in (1, -1):                                                              # side plating in long courses, opened up round every fitting
    for za, zb in ((-9.0, -7.3), (-7.2, -5.5), (-5.4, -3.7), (-3.6, -1.9), (-1.8, -.1)):
        y = -41.2
        while y < 49:
            L = r_.choice((3.2, 4.4, 5.6))
            c, z = y + L / 2, (za + zb) / 2
            hw_, k0, k1 = keel(c)
            ok = za > k0 + 1.0 and zb < k1 - 2.4 and y + L < 49.5
            if s > 0 and y + L > -9.6 and y < 9.6 and zb < -2.6 or (s > 0 and y < 9.6 and y + L > -9.6 and za < -2.6):
                ok = False
            if any(q == s and abs(c - yy) < L / 2 + a and abs(z - zz) < .85 + b_ for q, yy, zz, a, b_ in clear):
                ok = False
            if ok:
                plate(bm, side(s, c, z), 0, 0, L - .16, zb - za - .12, r_.uniform(.10, .20), r_.choice((GRAPH, GRAPH, SLATE, SLATE, GRAPH)), .07)
            y += L
for y0_, y1_ in ((-36, -30), (-29.6, -24.4), (-23.6, -17.4), (-16.6, -11.2), (-10, -3.4), (-3, 3), (3.4, 10), (11.4, 17), (17.6, 23.4), (24.2, 29.4), (30.6, 37), (37.6, 44)):
    c = (y0_ + y1_) / 2
    w = keel(c)[0] - 1.6
    for x, k in ((-w * .70, .56), (0, .74), (w * .70, .56)):
        plate(bm, belly(c, x), 0, 0, w * k, y1_ - y0_ - .1, .16, r_.choice((GRAPH, SLATE, GRAPH)), .08)
for y in (-37, -30, -17, -10.6, 10.6, 24, 38):                                      # ring frames, proud of the plating
    pts = [keel_loop(y + d, .30) for d in (-.32, .32)]
    ins = [keel_loop(y + d, -.2) for d in (-.32, .32)]
    for i in range(8):
        j = (i + 1) % 8
        if y in (-10.6, 10.6) or i != 4:
            skin(bm, [[pts[0][i], pts[0][j], ins[0][j], ins[0][i]], [pts[1][i], pts[1][j], ins[1][j], ins[1][i]]], SLATE)
for u in (.20, .37, .54):                                                      # arms that carry the cases
    for s in (1, -1):
        y = CY0 + CYL * u
        p, q = Vector((s * (keel(y)[0] - .4), y, 1.0)), case(s, u, .80, -1.2)
        for d in (-1.1, 1.1):
            rod(bm, p + Vector((0, d * 1.6, -.8)), q + Vector((0, d * .7, 0)), .30, STEEL, 8)
        block(bm, (p.x - s * .3, p.x + s * .8), (y - 2.6, y + 2.6), (-.4, 2.0), SLATE, .25)
for s, y, z in PODS:                                                           # drop pods: lifeboats that the Mandate calls returns
    fr = side(s, y, z)
    turned(bm, fr, [(1.62, -.2), (1.62, .22), (1.44, .34), (1.30, .34), (1.26, .16)], [SLATE, SLATE, STEEL, SOOT], 16, caps=(GRAPH, SOOT))
    turned(bm, fr, [(1.22, .05), (1.22, .24), (.98, .44)], VIOLET, 8)
    plate(bm, fr, 0, 0, .9, .14, .52, CORE, .02, base=.3)
    for a in range(4):
        turned(bm, fr @ Matrix.Rotation(math.pi / 4 + a * math.pi / 2, 4, "Z") @ Matrix.Translation((1.46, 0, .3)), [(.09, 0), (.09, .1)], STEEL, 6)
for s in (1, -1):                                                              # few windows: two short rows, deep behind bars
    windows(bm, side(s, 24.3, -8.05 if s < 0 else -8.05), 0, 0, 4, 1.4, .80, .46)
    windows(bm, side(s, 33.8, -1.0), 0, 0, 2, 1.4, .80, .46)
windows(bm, side(-1, 0, -8.3), 0, 0, 7, 1.4, .80, .46)
windows(bm, side(-1, -14, -5.0), 0, 0, 3, 1.4, .80, .46)
for s in (1, -1):                                                              # collars, one a side, clear of the lances and pods
    docking_port(bm, side(s, PORT_Y, PORT_Z), .55)
    for y, z in ((-13.2, -8.6), (44.0, -4.4)):                                 # flank thrusters
        rcs(bm, side(s, y, z), 0, 0, 1.0, marks["RCS"], (1,))                 # none upward: the case is there
    vent(bm, side(s, 43.6, -1.6), 0, 0, 4.6, 1.9, True)
    vent(bm, side(s, 30.3, -8.2 + .3), 0, 0, 2.6, 1.3, True)
    seal(bm, side(s, -14.2 if s > 0 else -20, -1.0 if s > 0 else -5.2, .1), 0, 0, 1.5)
for y, x in ((-27, 5.6), (-27, -5.6), (41, 4.2), (41, -4.2)):
    rcs(bm, belly(y, x), 0, 0, 1.0, marks["RCS"])
for y in (-20, 6, 33):
    shield_emitter(bm, belly(y, 0, .1), .8)
# sensors under the bow: a phased plate, a turning ball, whip aerials
plate(bm, belly(-34.5), 0, 0, 4.4, 3.4, .5, SLATE, .3)
turned(bm, belly(-34.5, 0, .5), [(1.3, 0), (1.3, .3), (1.05, .7), (.5, 1.05)], [STEEL, SOOT, VIOLET], 16)
for x in (-1.6, 1.6):
    rod(bm, belly(-38.5, x) @ Vector((0, 0, 0)), belly(-38.5, x) @ Vector((0, .6, 2.6)), .06, STEEL, 6)
finish(bm, "KeelArmour", root)

# ---------------------------------------------------------------- handrails: from each airlock to the bay, the guns and the drive
bm = bmesh.new()
for s in (1, -1):
    for z, y0_, y1_ in ((-1.75, 11.2, 32.0), (-2.05, 38.8, 46.5), (-2.2, -34, -11.2)) + (((-1.2, -9.8, 9.8),) if s < 0 else ((-2.05, -9.8, 9.8),)):
        n = max(1, round((y1_ - y0_) / 2.4))
        pts = [side(s, y0_ + (y1_ - y0_) * i / n, z, .55).translation for i in range(n + 1)]
        run(bm, pts, .045, PALE)
        for p in pts:
            rod(bm, p, p - Vector((s * .65, 0, 0)), .035, STEEL, 6)
        marks["Grab"] += [((pts[i] + pts[i + 1]) / 2, side(s, 0, 0).to_3x3() @ Z) for i in range(0, n, 3)]
    for i in range(6):                                                         # rungs from the airlock sill down to the belly
        fr = side(s, AIRLOCK_Y - 1.25, AIRLOCK_Z + 2.2 - i * .55)
        rail(bm, fr, 0, 0, .5)
for s in (1, -1):                                                              # boot path down the flank, a pale dashed line under the rail
    for i in range(24):
        y = -33 + i * 3.3
        if keel(y)[0] and not (s > 0 and abs(y) < 9.5):
            plate(bm, side(s, y, -2.55 if y < 32 else -2.6, .16), 0, 0, 1.6, .10, .06, PALE, .01)
finish(bm, "Handrails", root)

# ================================================================ bow head, chin and torpedo tubes
bm = bmesh.new()
P = lambda pts, z, g=0.0: [Vector((x * (1 - g / 8), y + g, z)) for x, y in pts]
z0, z1 = HEAD_Z
skin(bm, [P(CHIN, -6.1), head_ring(z0)], INDIGO, caps=(GRAPH, GRAPH))
skin(bm, [head_ring(z0), head_ring(BAND[0] - .30)], GRAPH)
skin(bm, [head_ring(BAND[1] + .30), head_ring(z1), P(ROOF, z1 + .85)], [GRAPH, SLATE])
band = bmesh.new()                                                              # glass, mullions and posts of the window band; the bridge file has its own, so hide this too
dummy = bmesh.new()                                                            # stand-in for the lit room behind the glass; hide it when the bridge is loaded
skin(dummy, [head_ring(BAND[0] - .28, 2.6), head_ring(BAND[1] + .28, 2.6)], SLATE)
S_ = STRETCH
for i in range(5):
    fr, L = facet(i)
    n = PANES[i]
    a, b_ = head_ring(BAND[0] - .1, .30), head_ring(BAND[1] + .1, .30)
    c, d = head_ring(BAND[0] - .1, .36), head_ring(BAND[1] + .1, .36)
    skin(band, [[a[i], a[i + 1], b_[i + 1], b_[i]], [c[i], c[i + 1], d[i + 1], d[i]]], GLASS)
    for k in range(1, n):                                                      # deep mullions
        plate(band, fr, (k / n - .5) * L, (BAND[0] + BAND[1]) / 2 * S_, .34, (BAND[1] - BAND[0] + .5) * S_, .20, SLATE, .1, base=-.62)
    for z, h in ((BAND[0] - .20, .40), (BAND[1] + .20, .40)):
        plate(band, fr, 0, z * S_, facet(i, z)[1], h, .16, SLATE, .08, base=-.62)
    plate(bm, fr, 0, (z1 - .12) * S_, facet(i, z1)[1] - .1, .42, .66, SLATE, .16, base=-.3)      # hood the upper shutters rise behind
    plate(bm, fr, 0, (z0 + .10) * S_, facet(i, z0)[1] - .5, .09, .16, CORE, .01, base=0)          # signal light along the jaw
    w0, w1 = head_ring(1.9, 2.52)[i], head_ring(1.9, 2.52)[i + 1]
    plate(dummy, frame((w0 + w1) / 2, fr.to_3x3() @ Z, Z), 0, 0, (w1 - w0).length * .8, .5, .05, WINDOW, .02, base=0)
    for q in (.28, .72):                                                       # room lights and a console, seen through the glass
        m = head_ring(BAND[1] + .28, 1.4)
        plate(dummy, frame(m[i].lerp(m[i + 1], q), -Z, m[i + 1] - m[i]), 0, 0, .3, 1.5, .1, WINDOW, .03, base=0)
for i in range(1, 5):                                                          # corner posts, wide enough for the shutters to run in
    lps = []
    for z in (z0, BAND[0] - .2, BAND[1] + .2, z1):
        c, w = head_ring(z, -.52)[i], .50 + .10 * (z1 - z) / (z1 - z0)
        r0, r1, r2 = head_ring(z)[i - 1], head_ring(z)[i], head_ring(z)[i + 1]
        e, f = (r0 - r1).normalized(), (r2 - r1).normalized()
        o, o2 = head_ring(z, -.52), head_ring(z, .5)[i]
        lps.append([o2 + e * w, r1 + e * w, c + e * w, c, c + f * w, r1 + f * w, o2 + f * w])
    skin(bm, lps[:2], SLATE)
    skin(band, lps[1:3], GRAPH)
    skin(bm, lps[2:], SLATE)
for x in (-4.6, -1.65, 1.65, 4.6):                                             # four tubes in the chin
    y = -49.4 if abs(x) < 3 else -47.7
    m = frame((x, y + 3.2, -3.7), -Y, Z)
    turned(bm, m, [(1.15, 0), (1.15, 2.7), (1.02, 3.2), (.74, 3.2), (.70, .4)], [SLATE, STEEL, STEEL, SOOT], 16, caps=(GRAPH, SOOT))
    for a in range(3):
        plate(bm, m @ Matrix.Rotation(a * 2 * math.pi / 3 + math.pi / 2, 4, "Z") @ frame((1.12, 0, 1.5), X, Z), 0, 0, .3, 2.0, .16, VIOLET, .04)
    marks["Launcher"].append((m @ Vector((0, 0, 3.25)), -Y))
finish(bm, "BowHead", root)
finish(band, "BridgeWindows", root)
finish(dummy, "Helper_BridgeDummy", root)
shutters = []                                                                  # battle shutters: shut, they leave a slit; open, the whole window
for tag, za, zb in (("Upper", SLIT[1], BAND[1] + .12), ("Lower", BAND[0] - .12, SLIT[0])):
    for i in range(5):
        bm = bmesh.new()
        fr = facet(i)[0]
        L = facet(i, zb + 1.2 if tag == "Upper" else zb)[1] - (.30 if 0 < i < 4 else .1)
        n = max(2, round(L / 1.2))
        plate(bm, fr, 0, (za + zb) / 2 * S_, L, (zb - za) * S_, .42, GRAPH, .10, base=.22)
        plate(bm, fr, 0, (za + .10 if tag == "Upper" else zb - .10) * S_, L - .3, .10, .47, STEEL, .02, base=.3)
        for q in range(1, n):
            plate(bm, fr, (q / n - .5) * L, (za + zb) / 2 * S_, .12, (zb - za - .3) * S_, .47, SLATE, .02, base=.3)
        c = fr @ Vector((0, (za + zb) / 2 * S_, .3))
        shutters.append((pivoted(bm, f"BridgeShutter{tag}_{i + 1:02d}", c), fr.to_3x3() @ Y * (1.26 if tag == "Upper" else -1.24)))

# ================================================================ lances: the ship is built round these two guns
lances = []
for k, (s, tag) in enumerate(SIDES):
    x, z = s * LANCE[0], LANCE[1]
    bm = bmesh.new()
    m = frame((x, -13.5, z), -Y, Z)
    oct_ = lambda r, q, sq=1.0: [m @ Vector((r * sq * math.cos(a), r * math.sin(a), q)) for a in [math.pi / 8 + i * math.pi / 4 for i in range(8)]]
    skin(bm, [oct_(1.5, 0), oct_(2.3, 2.6), oct_(2.45, 14), oct_(2.45, 22), oct_(1.95, 27.5), oct_(1.75, 28)], [SLATE, GRAPH, GRAPH, SLATE, STEEL], caps=(SLATE, SOOT))
    for q in (4, 9, 14, 19, 24):
        skin(bm, [oct_(2.62 if q < 22 else 2.4, q - .35), oct_(2.62 if q < 22 else 2.4, q + .35)], STEEL if q == 14 else SLATE)
    for i in range(12):                                                        # heat fins along the outboard flank
        plate(bm, frame((x + s * 2.2, -13.5 - 10.0 - i * .34, z), s * X, Z), 0, 0, .12, 1.5, .62, STEEL, .02)
    plate(bm, frame((x + s * 2.2, -25.4, z), s * X, Z), 0, 0, 4.4, 1.2, .24, GLOW, .05)
    for y in (-18.5, -30.5):                                                   # pylons back to the keel
        a = keel(y)[0] - .5
        skin(bm, [[Vector((s * xx, yy, zz)) for yy, zz in ((y - 1.6, z - 1.0), (y + 2.2, z - 1.0), (y + 2.2, z + 1.0), (y - 1.6, z + 1.0))] for xx in (a, LANCE[0] - 1.6)], SLATE)
        run(bm, [Vector((s * a, y + 2.7, z + .3)), Vector((s * (LANCE[0] - 1.9), y + 2.7, z + .3))], .22, STEEL)
    finish(bm, "LanceHousing" + tag, root)
    bm = bmesh.new()
    m = frame((x, -40.2, z), -Y, Z)
    turned(bm, m, [(1.15, -6), (1.15, 1.6), (.95, 2.0), (.95, 9.0)], [STEEL, SLATE, SLATE], 16)
    for a in range(4):                                                         # four rails that focus the beam
        r = m @ Matrix.Rotation(a * math.pi / 2 + math.pi / 4, 4, "Z")
        skin(bm, [[r @ Vector((p, q, h)) for p, q in ((w0, -.26), (w1, -.18), (w1, .18), (w0, .26))] for h, w0, w1 in ((1.8, .8, 1.35), (9.0, .8, 1.30), (11.2, .72, 1.0))], [GRAPH, STEEL])
    for q in (3.4, 5.2, 7.0):
        turned(bm, m, [(1.18, q - .2), (1.18, q + .2)], STEEL, 16)
        turned(bm, m, [(1.02, q + .45), (1.02, q + .9)], CORE, 16)
    turned(bm, m, [(.60, 8.9), (.60, 9.5), (.3, 10.0)], CORE, 12)
    lances.append(pivoted(bm, f"Lance{tag}", (x, -40.2, z)))

# ---------------------------------------------------------------- turrets cover what the lances can't
turrets = []


def turret(p, n, fwd):
    k = len(turrets) + 1
    fr = frame(p, n, fwd)
    bm = bmesh.new()
    turned(bm, fr, [(1.75, -.6), (1.75, .22), (1.5, .34)], [SLATE, STEEL], 20)
    finish(bm, f"TurretRing_{k:02d}", root)
    bm = bmesh.new()
    skin(bm, [[Vector((x * g, y * g + .1, z)) for x, y in ((-1.1, -1.3), (1.1, -1.3), (1.35, -.2), (.9, 1.5), (-.9, 1.5), (-1.35, -.2))] for z, g in ((.3, 1), (.8, 1.05), (1.45, .68))], [GRAPH, VIOLET])
    for x in (-.52, .52):
        m = frame((x, .9, .86), Y, Z)
        turned(bm, m, [(.26, 0), (.26, 1.2), (.17, 1.3), (.17, 3.0), (.24, 3.05), (.24, 3.4)], [SLATE, STEEL, STEEL, STEEL, SLATE], 10, caps=(GRAPH, CORE))
    ob = finish(bm, f"Turret_{k:02d}", root)
    ob.matrix_world = fr
    turrets.append((ob, fr @ Vector((0, 4.35, .86)), fr.to_3x3() @ Y))


for s in (1, -1):                                                              # two on the backs of the cases aft, two on the belly
    fr = case_frame(s, .745, .14, 1.15)
    turret(fr.translation, fr.to_3x3() @ Z, Y)
turret(belly(-20.5, 6.8).translation, -Z, -Y)
turret(belly(26.5, 0).translation, -Z, Y)
marks["Muzzle"] = [(Vector((s * LANCE[0], -51.6, LANCE[1])), -Y) for s, _ in SIDES] + [(p, d) for _, p, d in turrets]
for s, (ob, *_ ) in zip((1, -1), turrets[:2]):                                 # these two ride on the cases
    bpy.context.view_layer.update()
    for o in (ob, bpy.data.objects[ob.name.replace("Turret_", "TurretRing_")]):
        w = o.matrix_world.copy()
        o.parent = CASE[s]
        o.matrix_parent_inverse = Matrix()
        o.matrix_basis = Matrix.Translation(-CASE[s].location) @ w

# ================================================================ the seam drive: faster-than-light field coils on the ship's back
bm = bmesh.new()
COILS = [(1.5 + i * 6.2, 3.2 - i * .14) for i in range(8)]
line = [(y, keel(y)[2]) for y in range(-6, 50, 4)]
for s in (1, -1):                                                              # cradle rails either side of the coils
    for (a, za), (b, zb) in zip(line, line[1:]):
        w = 4.3 - .02 * a
        skin(bm, [[Vector((s * x, y, z)) for x, z in ((w - .5, q - .3), (w + .5, q - .3), (w + .25, q + .75), (w - .25, q + .75))] for y, q in ((a, za), (b, zb))], SLATE)
    run(bm, [Vector((s * 5.6, y, q + .35)) for y, q in line], .30, STEEL, 8)    # coolant mains
    run(bm, [Vector((s * 6.4, y, q + .30)) for y, q in line], .20, VIOLET, 8)
    for i in range(18):                                                        # heat fins standing in the open seam
        y = 4 + i * 2.5
        plate(bm, back(y, s * 5.0), 0, 0, 1.5, .16, 1.0, STEEL, .04)
for i in range(7):                                                             # burning bed between coils, under heavy louvres
    y = COILS[i][0] + 3.1
    plate(bm, back(y, 0), 0, 0, 6.0, 3.6, .30, SOOT, .1)
    plate(bm, back(y, 0), 0, 0, 4.9, 3.1, .42, GLOW, .3, base=0)
    for q in (-1.2, -.4, .4, 1.2):
        plate(bm, back(y, 0), 0, q, 5.6, .34, .80, GRAPH, .14, base=0)
for y, r in COILS:                                                             # yokes that hold each coil
    zc = keel(y)[2] - .9
    for s in (1, -1):
        block(bm, (s * (r + .15), s * (r + 1.3)), (y - 1.0, y + 1.0), (zc - .6, zc + 1.5), GRAPH, .2)
finish(bm, "DriveCradle", root)
coils, glows = [], []
for i, (y, r) in enumerate(COILS):
    zc = keel(y)[2] - .9
    bm = bmesh.new()
    m = frame((0, 0, 0), Y, Z)
    turned(bm, m, [(r * .55, -.75), (r * .92, -.85), (r, -.6), (r, .6), (r * .92, .85), (r * .55, .75)], [GRAPH, STEEL, SLATE, STEEL, GRAPH], 32)
    for a in range(12):
        plate(bm, m @ Matrix.Rotation(a * math.pi / 6, 4, "Z") @ frame((r, 0, 0), X, Z), 0, 0, .55, .95, .16, VIOLET if a % 3 else STEEL, .05)
    c = pivoted(bm, f"FieldCoil_{i + 1:02d}", (0, 0, 0))
    c.location = (0, y, zc)
    coils.append(c)
    bm = bmesh.new()
    for a in range(12):
        plate(bm, m @ Matrix.Rotation((a + .5) * math.pi / 6, 4, "Z") @ frame((r, 0, 0), X, Z), 0, 0, .22, 1.0, .13, CORE, .03)
    for q in (-1, 1):
        turned(bm, frame((0, q * .87, 0), q * Y, Z), [(r * .80, 0), (r * .80, .05), (r * .62, .05), (r * .62, 0)], CORE, 32)
    g = pivoted(bm, f"FTLGlow_{i + 1:02d}", (0, 0, 0), c)
    glows.append(g)
    marks["FTL"].append((Vector((0, y, zc + r + .4)), Z))

# ================================================================ sublight engines
bm = bmesh.new()
burn = []
rr = lambda w, h, c: [(-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c)]
EX, EZ, EY = 3.75, -1.7, 55.2
skin(bm, [keel_loop(51), [Vector((x, 52.2, z + EZ)) for x, z in rr(6.9, 3.7, 1.2)]], SLATE)
for s in (1, -1):
    lp = lambda w, h, c, y: [Vector((s * EX + x, y, z + EZ)) for x, z in rr(w, h, c)]
    skin(bm, [lp(3.2, 3.2, 1.0, 51.8), lp(3.45, 3.45, 1.1, 53.0), lp(3.3, 3.3, 1.0, EY), lp(2.75, 2.75, .8, EY), lp(2.5, 2.5, .8, 53.4)], [GRAPH, SLATE, STEEL, SOOT], caps=(GRAPH, SOOT))
    for i in range(5):                                                         # emitter grid
        block(bm, (s * EX - 2.6, s * EX + 2.6), (53.9, 54.6), (EZ - 2.0 + i - .13, EZ - 2.0 + i + .13), STEEL, .04)
    block(bm, (s * EX - .15, s * EX + .15), (53.7, 54.7), (EZ - 2.6, EZ + 2.6), STEEL, .04)
    for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1)):                          # gimbal rams
        rod(bm, (s * EX + a * 2.9, 51.6, EZ + b * 2.9), (s * EX + a * 3.25, 53.6, EZ + b * 3.25), .24, STEEL, 8)
    g = bmesh.new()
    skin(g, [[Vector((s * EX + x, y, z + EZ)) for x, z in rr(2.42, 2.42, .8)] for y in (53.42, 53.5)], CORE)
    burn.append(pivoted(g, f"DriveGlow_{1 if s > 0 else 2:02d}", (s * EX, 53.42, EZ)))
    marks["Main"].append((Vector((s * EX, EY + .1, EZ)), Y))
finish(bm, "Engines", root)

exec(compile(open(os.path.join(HERE, "ship_systems.py"), encoding="utf8").read(), "ship_systems.py", "exec"))
