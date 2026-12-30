"""Builds the bridge of the Unspoken Answer, a walkable room behind the shuttered brow of the citadel.

Run:  python ../tools/run_blender.py build_bridge.py [view names]      (after build_character.py)

Writes unspoken_answer_bridge.blend/.glb and renders 12 to 14. Metres; origin on the lower floor, forward is -Y.
The room steps up toward the bow. In the closed pit four officers sit back to back in tall booths and work from sound and
instruments alone. A stair climbs to the flight deck behind the brow, where Pilot and Reply sit at low consoles and Holder,
Doubt and Courier stand. When the ship is hiding, the armoured shutter is down and nobody aboard sees out. When it opens,
the whole deck looks over the bow. The window is the one on the hull, in the same place: Ship_Origin marks the ship's origin.
"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "build_ship.py"), encoding="utf8") as f:
    exec(f.read().split("# ======================== KIT END")[0])
SELVANE_GUEST = True
with open(os.path.join(HERE, "build_character.py"), encoding="utf8") as f:
    exec(f.read().split("# ======================== SHARED END")[0])
MATS.append(material("Window pane", (.10, .08, .13), 0, .04, 0, .05))
MATS.append(material("Seat cloth", (.052, .030, .058), 0, .85))
PANE, SEAT = len(MATS) - 2, len(MATS) - 1
root = new_empty("UnspokenAnswerBridge", None, size=1)
add = lambda bm, x, y, z, sx, sy, sz, m, rot=Matrix(): box(bm, T(x, y, z) @ rot, (sx, sy, sz), m)

# ================================================================ the room
UP = 2.1                                             # flight deck height
SHIP = Vector((5.0, -15.1, 5.9))                     # where this room's origin lies inside the ship; same axes
TOP, REAR = 5.1, 3.2
new_empty("Ship_Origin", root, T(*-SHIP), 2, "ARROWS")
ROOM = {"Floor": ((0, 0, -1), (0, 0, 0)), "Ceiling": ((0, 0, 1), (0, 0, TOP)), "Brow": ((.12, -.78, 1), (0, -3.964, 3.48)),
        "Front": ((0, -1, 0), (0, -5.75, 0)), "Rear": ((0, 1, 0), (0, REAR, 0)), "Port": ((1, 0, 0), (5.45, 0, 0)), "Stbd": ((-1, 0, 0), (-5.45, 0, 0)),
        "PortSlope": ((1, 0, .85), (5.45, 0, 2.7)), "StbdSlope": ((-1, 0, .62), (-5.45, 0, 2.5))}
room = Shell(ROOM, 0, .3, .25, (1.9, 1.15))
window = room.carve("Brow", (.35, -3.91, 3.48), 5.9, 3.3)
assert not Shell.misfit
door_o = room.carve("Rear", (0, REAR, 1.16), 1.5, 2.3)               # reaches the floor, so the fit report for it doesn't matter
flip = R(180, "X")
for name, f in room.facets.items():
    bm = bmesh.new()
    for pts, _ in f.pieces:                          # panels face into the room
        inner = [(x, -y) for x, y in pts][::-1]
        poly(bm, [f.fr @ flip @ Vector((*p, -.012)) for p in inner], SHADOW)
        plates(bm, f.fr @ flip, inner, -.012, .012 if name == "Floor" else .03, (1.0, 1.0) if name == "Floor" else (1.9, 1.15), .025, BLACK if name in ("Floor", "Ceiling", "Rear") else PLUM)
    finish(bm, f"Room_{name}", root)
bm = bmesh.new()
for key, (p, q, _, _) in room.edges.items():         # structural members along every fold, with a thin light beside the upper ones
    a, b_ = key
    up = -(room.n[a] + room.n[b_]).normalized()
    fr = basis(q - p, up, (p + q) / 2)
    ln = (q - p).length
    box(bm, fr @ T(0, 0, .03), (ln, .20, .14), SILVER if "Brow" in key else BLACK)
    if min(p.z, q.z) > 2.3 and "Front" not in key:
        box(bm, fr @ T(0, 0, .11), (ln - .5, .035, .03), LIGHT)
for y in (-1.3, .5, 2.3):                            # hull frames
    for s, x, z0, xt in ((1, 5.45, 2.7, 3.41), (-1, -5.45, 2.5, -3.84)):
        add(bm, x - s * .07, y, z0 / 2, .14, .20, z0, BLACK)
        rod_ = Vector((xt - x, 0, TOP - z0))
        box(bm, basis(rod_, (-s, 0, -.8), Vector(((x + xt) / 2 - s * .05, y, (TOP + z0) / 2 - .05))), (rod_.length, .20, .14), BLACK)
    add(bm, -.21, y, TOP - .07, 7.1, .20, .14, BLACK)
    for x in (-2.5, 0, 2.5):                         # ceiling lamps over the booths
        add(bm, x, y + .45, TOP - .05, .8, .16, .05, CABIN)
for x in (-1.45, 1.45):                              # air ducts and grilles
    add(bm, x, .85, TOP - .23, .42, 4.6, .28, PLUM)
    for j in range(5):
        add(bm, x, -1.0 + j * .85, TOP - .38, .30, .30, .03, SILVER)
        for k_ in range(3):
            add(bm, x, -1.08 + j * .85 + k_ * .08, TOP - .40, .24, .03, .02, SHADOW)
finish(bm, "RoomFrames", root)

# ---- window: three panes, heavy mullions and the shutter outside
bm = bmesh.new()
W, H = 5.9, 3.3
for x in (-2.85, -.75, .75, 2.85):
    box(bm, window @ T(x, 0, .12), (.20, H, .30), SILVER)
for y in (-1.56, 1.56):
    box(bm, window @ T(0, y, .12), (W, .20, .42), SILVER)
for x in (-1.8, 0, 1.8):                             # small warning lamps at the foot of each pane
    box(bm, window @ T(x, -1.50, -.06), (.5, .05, .05), LIGHT)
finish(bm, "WindowFrame", root)
bm = bmesh.new()
for x, w in ((-1.8, 1.92), (0, 1.32), (1.8, 1.92)):
    box(bm, window @ T(x, 0, .12), (w, 2.94, .05), PANE)
finish(bm, "WindowPanes", root)
low = min(("-y", "+y"), key=lambda s: edge(window @ T(0, 0, .30), s, W, H).translation.z)
hinged_door(root, "WindowShutter", edge(window @ T(0, 0, .30), low, W, H), low, W, H, "WindowShutter_Open", (1, 60), 156, k=.6, thick=.24, tone=PLUM, actuators=False)

# ---- pressure door
bm = bmesh.new()
for s in (-1, 1):
    add(bm, s * .84, REAR + 0.00, 1.25, .20, .30, 2.5, SILVER)
    add(bm, s * .98, REAR + -0.14, 1.35, .10, .06, .9, LIGHT)
add(bm, 0, REAR + 0.00, 2.42, 1.88, .30, .24, SILVER)
add(bm, 0, REAR + 0.00, .02, 1.5, .34, .05, SILVER)
add(bm, 1.30, REAR + -0.08, 1.25, .22, .08, .34, BLACK)
add(bm, 1.30, REAR + -0.13, 1.32, .14, .02, .10, LIGHT)
for x in (-1.05, 1.05):                              # the start of the corridor beyond
    add(bm, x, REAR + 1.10, 1.3, .1, 2.0, 2.6, PLUM)
    add(bm, x * .94, REAR + 1.10, 1.1, .03, 1.9, .05, LIGHT)
add(bm, 0, REAR + 1.10, -.03, 2.1, 2.0, .06, BLACK)
add(bm, 0, REAR + 1.10, 2.55, 2.1, 2.0, .1, BLACK)
add(bm, 0, REAR + 1.10, 2.48, .3, 1.6, .04, CABIN)
add(bm, 0, REAR + 2.10, 1.3, 2.1, .08, 2.6, PLUM)
add(bm, 0, REAR + 2.05, 1.12, 1.24, .06, 2.24, SILVER)       # a shut pressure door to the rest of the ship
for s in (-1, 1):
    add(bm, s * .275, REAR + 2.01, 1.10, .53, .05, 2.12, BLACK)
    for z in (.4, 1.1, 1.8):
        add(bm, s * .275, REAR + 1.98, z, .42, .04, .10, SILVER)
add(bm, 0, REAR + 1.98, 2.31, .5, .03, .05, RED)
finish(bm, "DoorFrame", root)
collision("PassageDoor", root, [(x, y, z) for x in (-1.05, 1.05) for y in (REAR + 1.98, REAR + 2.2) for z in (0, 2.6)])
for s in (-1, 1):
    collision(f"PassageWall_{'Stbd' if s < 0 else 'Port'}", root, [(s * x, y, z) for x in (1.0, 1.15) for y in (REAR, REAR + 2.1) for z in (0, 2.6)])
for s in (-1, 1):
    ab = "A" if s < 0 else "B"
    leaf = new_empty(f"Door_{ab}_Track", root, T(s * .375, REAR + .02, 1.16), .3)
    bm = bmesh.new()
    box(bm, Matrix(), (.74, .10, 2.28), PLUM)
    for z in (-.8, -.27, .27, .8):
        box(bm, T(0, 0, z), (.60, .14, .10), SILVER)
    box(bm, T(-s * .30, 0, 0), (.05, .15, 1.2), LIGHT)
    d = finish(bm, f"Door_{ab}", leaf)
    collision(f"Door_{ab}", d, box_points(Matrix(), (.74, .14, 2.28)))
    keys("Door_Open", d, "location", [(1, (0, 0, 0)), (5, (0, 0, 0)), (35, (s * .74, 0, 0))])

# ================================================================ the walkway
bm = bmesh.new()
DECKS = [(-5.40, 5.40, -5.70, -1.50)]
for x0, x1, y0, y1 in DECKS:
    add(bm, (x0 + x1) / 2, (y0 + y1) / 2, UP - .08, x1 - x0, y1 - y0, .16, BLACK)
    nx, ny = max(1, round((x1 - x0) / .9)), max(1, round((y1 - y0) / .9))
    for i in range(nx):
        for j in range(ny):
            add(bm, x0 + (i + .5) * (x1 - x0) / nx, y0 + (j + .5) * (y1 - y0) / ny, UP + .005, (x1 - x0) / nx - .04, (y1 - y0) / ny - .04, .02, PLUM if (i + j) % 4 else BLACK)
STEPS, TREAD, WIDE = 10, .27, 1.5                    # one stair on the middle line, from the door to the window
for j in range(STEPS):
    z = UP * (1 - (j + 1) / (STEPS + 1))
    add(bm, 0, -1.5 + (j + .5) * TREAD, z - .02, WIDE, TREAD + .02, .05, SILVER)
    add(bm, 0, -1.5 + j * TREAD + .01, z + .085, WIDE, .02, .16, SHADOW)
    add(bm, 0, -1.5 + (j + 1) * TREAD, z - .005, WIDE - .3, .02, .03, LIGHT)
for s in (-1, 1):
    a, b_ = Vector((s * (WIDE / 2 + .02), -1.5, UP - .10)), Vector((s * (WIDE / 2 + .02), -1.5 + STEPS * TREAD, .06))
    box(bm, basis(b_ - a, (0, .5, 1), (a + b_) / 2), ((b_ - a).length, .06, .26), SILVER)


def railing(points, gaps=()):
    """Posts, a hand rail 1 m up, a mid rail and a light along the deck edge."""
    for a, b_ in zip(points, points[1:]):
        a, b_ = Vector(a), Vector(b_)
        n = max(1, round((b_ - a).length / 1.1))
        for i in range(n + 1):
            p = a.lerp(b_, i / n)
            rod(bm, p, p + Z * 1.0, .020, SILVER, 6)
        rod(bm, a + Z * 1.0, b_ + Z * 1.0, .026, SILVER, 8)
        rod(bm, a + Z * .5, b_ + Z * .5, .014, SILVER, 6)
        d = b_ - a
        if abs(d.z) < .01:
            box(bm, basis(d, Z, (a + b_) / 2 - Z * .06), (d.length, .10, .05), LIGHT)


for s in (-1, 1):
    railing([(s * 5.35, -1.55, UP), (s * .82, -1.55, UP), (s * .82, -1.5 + STEPS * TREAD, .0)])
rod(bm, (-3.4, -4.62, UP + .74), (3.4, -4.62, UP + .74), .024, SILVER, 8)     # grab bar below the window
for x in (-3.4, -1.15, 1.15, 3.4):
    rod(bm, (x, -4.95, UP + .02), (x, -4.62, UP + .74), .02, SILVER, 6)
for x in (-4.9, -3.0, -1.0, 1.0, 3.0, 4.9):          # props under the deck, and lockers between them
    rod(bm, (x, -1.72, 0), (x, -1.72, UP - .1), .05, SILVER, 8)
for i in range(10):
    x = -4.72 + i * .9 + (.62 if i > 4 else 0)
    add(bm, x, -2.10, .96, .84, .7, 1.88, PLUM if i % 3 else BLACK)
    add(bm, x, -1.73, 1.25, .30, .03, .05, LIGHT if i % 4 == 1 else SILVER)
    add(bm, x, -1.74, .60, .60, .02, .50, SHADOW)
finish(bm, "Walkway", root)

bm = bmesh.new()                                     # the Holder's stand: a narrow split lectern between the two fliers, one half for the Holder and one for Doubt
LEC = T(.10, -3.05, UP) @ R(180, "Z")
for s in (-1, 1):
    loft(bm, [[LEC @ Vector((s * x, y, z)) for x, y, z in ((.30, .02, 0), (.54, .02, 0), (.54, .16, 0), (.30, .16, 0))],
              [LEC @ Vector((s * x, y, z)) for x, y, z in ((.24, -.02, .95), (.66, -.02, .95 + .03), (.66, .22, 1.10 + .03), (.24, .22, 1.10))]][::s], PLUM)
    box(bm, LEC @ T(s * .45, .095, 1.055) @ R(32, "X"), (.30, .20, .02), GLASS)
    for i in range(3):
        box(bm, LEC @ T(s * (.36 + i * .09), .085, 1.062) @ R(32, "X"), (.05, .10, .02), LIGHT if i == 1 else SILVER)
for x, y, yaw in ((3.7, -2.95, 0), (-3.7, -2.95, 0)):        # small desks at both ends: the Courier's, and one for guests
    e = T(x, y, UP) @ R(yaw, "Z")
    box(bm, e @ T(0, -.10, .98) @ R(24, "X"), (.70, .24, .04), BLACK)
    box(bm, e @ T(0, -.10, 1.005) @ R(24, "X"), (.50, .16, .02), GLASS)
    box(bm, e @ T(.28, -.10, 1.01) @ R(24, "X"), (.05, .14, .03), LIGHT)
    box(bm, e @ T(0, -.18, .50), (.10, .08, .96), SILVER)
for j in range(4):                                   # sealed message tubes the Courier carries down to the booths
    rod(bm, (-4.85, -2.60 + j * .16, UP + .40), (-4.85, -2.60 + j * .16, UP + .80), .045, SILVER if j % 2 else LIGHT, 10)
add(bm, -4.85, -2.36, UP + .20, .16, .8, .40, BLACK)
finish(bm, "StandingStations", root)

# ================================================================ the booths
PAIRS = [(-2.75, .52, 6), (2.75, .52, -6)]           # x, y, yaw: two pairs in the pit, turned a little towards the stair
JOBS = ["Pilot", "Drive", "Ear", "Reader", "Silence", "Reply"]
FLIERS = ("Pilot", "Reply")                          # these two sit on the deck, and nothing at their station rises into the view


def booth(bm, e, wing, job):
    """One seat facing local -Y. wing is the side with the tall screen wall; the other side is open to step in."""
    low = job in FLIERS
    b = lambda x, y, z, sx, sy, sz, m, rot=Matrix(): box(bm, e @ T(x, y, z) @ rot, (sx, sy, sz), m)
    p3 = lambda *q: e @ Vector(q)
    # seat: cushion top at .43 m, back, head rest, lap restraint
    loft(bm, [[p3(x, y, z) for x, y in ((-.20, .14), (.20, .14), (.22, -.36), (-.22, -.36))][::-1] for z in (.32, .40)][::1], BLACK)
    loft(bm, [[p3(x, y, z) for x, y in ((-.21 + c, .13), (-.21 + c, -.36 + c), (.21 - c, -.36 + c), (.21 - c, .13))] for z, c in ((.40, 0), (.425, .02))][::1], SEAT)
    b(0, .02, .16, .16, .22, .32, SILVER)
    b(0, .02, .02, .50, .50, .04, SILVER)
    for x in (-.115, .115):
        b(x, .200, .78, .19, .07, .62, SEAT, R(-4, "X"))
    b(0, .245, .74, .50, .05, .80, PLUM, R(-4, "X"))
    b(0, .225, 1.28, .24, .07, .20, SEAT)
    b(0, .262, 1.22, .10, .05, .36, SILVER)
    for x in (-.25, .25):                            # restraint anchors and arm rests
        b(x, .10, .42, .04, .06, .10, SILVER)
        b(x * 1.16, -.06, .640, .07, .34, .04, SEAT)
        b(x * 1.16, .10, .50, .04, .05, .26, SILVER)
    # desk on both sides of the knees, with a keyed panel and an angled screen
    b(0, -.62, .700, 1.36, .46, .05, PLUM)
    b(0, -.62, .728, 1.24, .36, .012, BLACK)
    for x in (-.60, .60):
        b(x, -.66, .34, .10, .34, .68, BLACK)
    for i in range(4):
        for j in range(10):
            lit = (i * 2 + j + len(job)) % 5 == 0
            b(-.52 + j * .055, -.50 - i * .06, .742, .042, .045, .018, LIGHT if lit else SILVER if (i + j) % 3 else BLACK)
    turned(bm, e @ T(.34, -.58, .734), ((0, .075), (.018, .075), (.026, .060), (.050, .030), (.062, .034), (.066, .020)), SILVER, 14)      # rotary control
    for i in range(4):
        b(.17 + i * .035, -.72, .752, .016, .05, .04, SILVER)
    scr = e @ T(0, -1.0, .82) @ R(-26, "X") if low else e @ T(0, -.93, .97) @ R(-64, "X")
    box(bm, scr, (1.24, .46, .05), BLACK)
    box(bm, scr @ T(0, 0, .03), (1.14, .38, .012), GLASS)
    r = random.Random(job)
    if job in ("Ear", "Reader"):                     # a voiceprint
        for i in range(22):
            box(bm, scr @ T(-.50 + i * .046, 0, .040), (.016, .04 + .26 * r.random() ** 1.6, .006), LIGHT, False)
    elif job in ("Pilot", "Reply"):                  # nested facets closing on a mark
        for i in range(4):
            w = .15 + i * .12
            for sx, sy, lx, ly in ((0, w * .36, w, .008), (0, -w * .36, w, .008), (w / 2, 0, .008, w * .72), (-w / 2, 0, .008, w * .72)):
                box(bm, scr @ T(sx - .22, sy * .9, .040), (lx, ly * .9, .006), LIGHT, False)
        for i in range(5):
            box(bm, scr @ T(.40, -.13 + i * .065, .040), (.10 + .16 * r.random(), .02, .006), CABIN if i == 2 else SILVER, False)
    else:                                            # stacked levels
        for i in range(7):
            box(bm, scr @ T(-.10, -.14 + i * .047, .040), (.25 + .55 * r.random(), .018, .006), LIGHT if i % 3 else CABIN, False)
    # one tall folded wing keeps this officer's work from the neighbours
    s = wing
    if low:
        for x in (-.62, .62):                        # console flanks and a slim seat frame that carries the visor
            loft(bm, [[p3(x + dx, y, z) for y, z in ((-.40, 0), (-.40, .70), (-.82, .74), (-1.22, .90), (-1.22, 0))] for dx in (-.03, .03)][::-1], PLUM)
        b(0, -1.20, .44, 1.22, .05, .88, BLACK)
        for x in (-.19, .19):
            b(x, .30, .80, .05, .06, 1.60, SILVER)
        return
    prof = [(.34, 0), (.34, 1.42), (.02, 1.60), (-.55, 1.42), (-1.02, 1.22), (-1.02, 0)]
    lay = lambda x: [p3(s * x, y, z) for y, z in prof]
    loft(bm, [lay(.70), lay(.76)] if s < 0 else [lay(.76), lay(.70)], PLUM)
    loft(bm, [[p3(s * .695, y, z) for y, z in ((-.10, 1.10), (-.60, 1.05), (-.60, 1.32), (-.10, 1.46))], [p3(s * .685, y, z) for y, z in ((-.10, 1.10), (-.60, 1.05), (-.60, 1.32), (-.10, 1.46))]][::-s], BLACK)
    rod(bm, p3(s * .73, .30, 1.44), p3(s * .73, .02, 1.605), .012, LIGHT, 6)
    rod(bm, p3(s * .73, .0, 1.605), p3(s * .73, -.55, 1.425), .012, LIGHT, 6)
    b(0, .30, .72, 1.40, .05, 1.44, BLACK)           # shared back wall
    rod(bm, p3(-s * .68, .24, .85), p3(-s * .68, .24, 1.35), .018, SILVER, 6)     # grab bar at the open side


place_ = {"Pilot": (T(1.80, -2.05, UP + .016), 1), "Reply": (T(-1.80, -2.05, UP + .016), -1)}
for (x, y, yaw), (front, back) in zip(PAIRS, (("Ear", "Reader"), ("Silence", "Drive"))):
    for job, turn in ((front, 0), (back, 180)):
        out_ = (1 if x > 0 else -1) * (1 if not turn else -1)          # the tall wing stands on the outer side
        place_[job] = (T(x, y, .012) @ R(yaw + turn, "Z") @ T(0, -.36, 0), out_)
seats = [(*place_[job], job) for job in JOBS]        # Seat_01 is the Pilot, on the left-hand side of the window
for e, wing, job in seats:
    bm = bmesh.new()
    booth(bm, e, wing, job)
    finish(bm, f"Booth_{job}", root)
for n, (e, wing, job) in enumerate(seats):           # pull-down visors, fed by cameras flush with the hull
    new_empty(f"Seat_{n + 1:02d}", root, e, .4, "ARROWS")
    pin = new_empty(f"Visor_{job}_Pin", root, e @ T(0, .20, 1.62), .1)
    bm = bmesh.new()
    rod(bm, (-.17, 0, 0), (.17, 0, 0), .022, SILVER, 10)
    for x in (-.15, .15):                            # drawn lowered: eyes are .29 m ahead of and .36 m below the pin
        rod(bm, (x, 0, 0), (x, -.30, -.09), .013, SILVER, 8)
        rod(bm, (x, -.30, -.09), (x, -.46, -.345), .013, SILVER, 8)
    outline = lambda x0, y0, y1: [Vector((sx * x0, y, z)) for sx, y, z in ((-1, y0, -.40), (1, y0, -.40), (1, y1, -.40), (-1, y1, -.40))]
    loft(bm, [[Vector((x, y, -.425)) for x, y in ((-.115, -.40), (-.115, -.49), (-.07, -.53), (.07, -.53), (.115, -.49), (.115, -.40))],
              [Vector((x, y, -.41)) for x, y in ((-.135, -.39), (-.135, -.50), (-.08, -.55), (.08, -.55), (.135, -.50), (.135, -.39))],
              [Vector((x, y, -.31)) for x, y in ((-.135, -.39), (-.135, -.50), (-.08, -.55), (.08, -.55), (.135, -.50), (.135, -.39))],
              [Vector((x, y, -.295)) for x, y in ((-.115, -.40), (-.115, -.49), (-.07, -.53), (.07, -.53), (.115, -.49), (.115, -.40))]], PLUM)
    box(bm, T(0, -.388, -.36), (.20, .008, .07), GLASS)
    box(bm, T(0, -.552, -.36), (.10, .008, .02), LIGHT)
    v = finish(bm, f"Visor_{job}", pin)
    v.rotation_euler = (math.radians(-78), 0, 0)
    keys("Visors_Lower", v, "rotation_euler", [(1, (math.radians(-78), 0, 0)), (4 + n * 2, (math.radians(-78), 0, 0)), (26 + n * 2, (0, 0, 0)), (40, (0, 0, 0))])
bm = bmesh.new()                                     # brackets that hold the visor pins to the shared back walls
for e, wing, job in seats:
    for x in (-.19, .19):
        box(bm, e @ T(x, .25, 1.53), (.03, .12, .24), SILVER)
finish(bm, "VisorBrackets", root)
for n, (x, y, yaw) in enumerate(((-.35, -2.52, 0), (.55, -2.52, 0), (-3.7, -2.45, 0))):       # Holder, Doubt, Courier
    new_empty(f"Stand_{n + 1:02d}", root, T(x, y, UP + .016) @ R(yaw, "Z"), .4, "ARROWS")

# ================================================================ working equipment round the walls
rq = random.Random(12)
bm = bmesh.new()
for i, x in enumerate((-4.6, -3.7, -2.8, -1.9, 2.0, 2.9, 3.8, 4.7)):     # record cabinets along the rear wall
    add(bm, x, REAR - 0.280, 1.02, .84, .50, 2.04, BLACK)
    for s in (-1, 1):
        add(bm, x + s * .40, REAR - 0.545, 1.02, .05, .04, 2.0, SILVER)
    for j in range(9):                               # pull-out trays, each with a handle, vents and a state lamp
        z = .20 + j * .205
        add(bm, x, REAR - 0.540, z, .72, .05, .185, PLUM if (i + j) % 4 else SHADOW)
        rod(bm, (x - .12, REAR - 0.590, z), (x + .12, REAR - 0.590, z), .010, SILVER, 8)
        for s in (-1, 1):
            rod(bm, (x + s * .12, REAR - 0.590, z), (x + s * .12, REAR - 0.555, z), .008, SILVER, 6)
        for k_ in range(4):
            add(bm, x - .30 + k_ * .035, REAR - 0.570, z, .014, .012, .11, SHADOW)
        add(bm, x + .30, REAR - 0.570, z, .045, .012, .03, LIGHT if rq.random() < .3 else SILVER)
    for j in range(3):                               # cable tails up into the ceiling
        pipe(bm, [(x - .2 + j * .2, REAR - 0.280, 2.04), (x - .2 + j * .2, REAR - 0.280, 2.75 + .12 * j), (x - .2 + j * .2, REAR - 0.100, 3.0 + .12 * j)], .028, SHADOW if j % 2 else SILVER, 10)
finish(bm, "RecordCabinets", root)
bm = bmesh.new()
for s, x in ((-1, -5.33), (1, 5.33)):                # service runs along both side walls
    for z, rr, m in ((2.18, .055, SILVER), (2.32, .040, PLUM), (.18, .050, SILVER)):
        a, b_ = Vector((x, -1.2, z)), Vector((x, 2.6, z))
        rod(bm, a, b_, rr, m, 12)
        for t in range(9):
            q = a.lerp(b_, (t + .5) / 9)
            turned(bm, basis(X, Y, q - Y * .04), ((0, rr), (0, rr + .02), (.08, rr + .02), (.08, rr)), SHADOW, 12, False)
            add(bm, q.x + s * .04, q.y, q.z, .08, .05, .05, BLACK)
    for y in (-.9, 1.6):                             # breathing sets and a fire bottle behind quick clips
        for dy in (0, .22):
            turned(bm, T(x - s * .02, y + dy, .85), ((0, .05), (.03, .075), (.42, .075), (.47, .05), (.50, .022), (.56, .022)), SILVER if dy else PLUM, 14)
            for z in (.95, 1.18):
                turned(bm, T(x - s * .02, y + dy, z), ((0, .076), (0, .086), (.03, .086), (.03, .076)), BLACK, 14, False)
        add(bm, x + s * .05, y + .11, 1.10, .06, .56, .80, BLACK)
        add(bm, x - s * .01, y + .11, 1.56, .03, .30, .05, LIGHT)
for f in ("Brow", "Port", "Stbd", "PortSlope", "StbdSlope", "Rear"):     # flush fasteners at the corners of the wall panels
    fc = room.facets[f]
    for pts, _ in fc.pieces:
        q = inset(pts, .16)
        for a, b_ in zip(q, q[1:] + q[:1]):
            a, b_ = Vector((*a, 0)), Vector((*b_, 0))
            for t in range(int((b_ - a).length / .62) + 1):
                v = a.lerp(b_, (t + .5) / (int((b_ - a).length / .62) + 1))
                turned(bm, fc.fr @ T(v.x, v.y, -.045) @ flip, ((0, .022), (.014, .022), (.020, .012)), SILVER, 8)
for x in (-3.0, 3.0):                                # cable trays under the ceiling, between the frames
    for s in (-1, 1):
        add(bm, x + s * .16, .85, TOP - .21, .02, 4.6, .10, SILVER)
    for j in range(16):
        add(bm, x, -1.35 + j * .29, TOP - .25, .32, .03, .02, SILVER)
    for j in range(4):
        rod(bm, (x - .10 + j * .066, -1.4, TOP - .215), (x - .10 + j * .066, 3.1, TOP - .215), .024, (SHADOW, PLUM, BLACK, SILVER)[j], 8)
finish(bm, "WallServices", root)

# ================================================================ collision
solid_racks = [(-5.02, -1.48), (1.58, 5.12)]
solid = lambda name, x0, x1, y0, y1, z0, z1: collision(name, root, [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])
solid("Floor", -5.45, 5.45, -1.75, REAR + 2.1, -.2, .012)
solid("Wall_Port", 5.45, 5.65, -5.75, REAR, 0, 2.7)
solid("Wall_Stbd", -5.65, -5.45, -5.75, REAR, 0, 2.5)
for tag, x, z0, xt in (("Port", 5.45, 2.7, 3.41), ("Stbd", -5.45, 2.5, -3.84)):      # the leaning upper walls
    collision(f"Slope_{tag}", root, [(a + (.2 if x > 0 else -.2) * k_, y, z) for a, z in ((x, z0), (xt, TOP)) for y in (-5.75, REAR) for k_ in (0, 1)])
solid("Wall_Front", -5.45, 5.45, -5.95, -5.75, 0, 2.7)
solid("Lockers", -5.2, 5.2, -2.45, -1.75, 0, UP - .16)
solid("Wall_RearA", -5.45, -.75, REAR, REAR + .2, 0, TOP)
solid("Wall_RearB", .75, 5.45, REAR, REAR + .2, 0, TOP)
solid("Wall_RearTop", -.75, .75, REAR, REAR + .2, 2.3, TOP)
collision("Window", root, [window @ Vector((x, y, z)) for x in (-5, 5) for y in (-1.7, 1.9) for z in (0, .2)])
for i, (x0, x1, y0, y1) in enumerate(DECKS):
    solid(f"Walkway_{i + 1}", x0, x1, y0, y1, UP - .16, UP + .015)
collision("Stair", root, [(x, y, z) for x in (-WIDE / 2, WIDE / 2) for y, z in ((-1.5, UP), (-1.5 + STEPS * TREAD, .05), (-1.5, 0))])
for i, (x0, x1) in enumerate(solid_racks):
    solid(f"Cabinets_{i + 1}", x0, x1, REAR - .55, REAR - .02, 0, 2.05)
for e, wing, job in seats:
    fly = job in FLIERS
    collision(f"Booth_{job}_Desk", root, box_points(e @ T(0, -.80, .47 if fly else .55), (1.3 if fly else 1.4, .84 if fly else .60, .94 if fly else 1.1)))
    collision(f"Booth_{job}_Seat", root, box_points(e @ T(0, .05, .21), (.5, .5, .42)))
    collision(f"Booth_{job}_Back", root, box_points(e @ T(0, .30, .72), (.5 if fly else 1.4, .1, 1.44)))
    if not fly:
        collision(f"Booth_{job}_Wing", root, box_points(e @ T(wing * .73, -.34, .72), (.08, 1.36, 1.44)))
for s, tag in ((1, "Port"), (-1, "Stbd")):
    solid(f"Rail_{tag}", min(s * .79, s * 5.4), max(s * .79, s * 5.4), -1.58, -1.52, UP, UP + 1.02)
    collision(f"StairRail_{tag}", root, [(s * (.82 + k_), y, z) for k_ in (-.03, .03) for y, z in ((-1.5, UP), (-1.5, UP + 1), (1.2, 0), (1.2, 1.0))])

# ================================================================ export
ALL = [root, *root.children_recursive]
unwrap(ALL)
bpy.context.view_layer.update()
REST = {o: o.matrix_basis.copy() for o in ALL}
for c in CLIPS:
    make_track(c, REST)
scene.frame_start, scene.frame_end = 1, 60
export("unspoken_answer_bridge.glb", ALL, REST)
seen = [o for o in ALL if o.type == "MESH" and not o.name.startswith("Collision_")]
print("TRIANGLES", count_tris(seen), "materials", len({m.name for o in seen for m in o.data.materials}), "clips", clip_lengths())
for o in ALL:
    if o.name.startswith("Collision_"):
        o.hide_render = True

# ================================================================ presentation: the crisis watch at their stations
LIGHTS, cam = space_scene()
for o, e_ in zip(LIGHTS, (3.0, 1.2, .8)):
    o.data.energy = e_
    o.rotation_euler = Vector((.25, .75, -.62)).to_track_quat("-Z", "Y").to_euler()
for p, e_, c in (((-2.6, .9, 4.4), 105, None), ((2.6, .9, 4.4), 105, None), ((0, 2.3, 4.2), 90, None), ((0, -1.2, 4.6), 95, None),
                 ((-4.6, -3.3, 3.6), 40, (1, .35, .6)), ((4.6, -3.3, 3.6), 40, (1, .35, .6)), ((0, REAR + 1.1, 2.2), 25, None), ((0, .6, .9), 20, (1, .3, .55))):
    lamp("Room lamp", p, e_ * 3.2, c or (1, .86, .74), .45)
with bpy.data.libraries.load(os.path.join(HERE, "selvane_crew.blend")) as (src, dst):
    dst.objects = [n for n in src.objects if n in ("SelvaneRig", "SelvaneCrew", "SelvaneHead")]
rig0 = next(o for o in dst.objects if o.type == "ARMATURE")
body0 = [o for o in dst.objects if o.type == "MESH"]
CREW = []


def crew_at(name, turns, drop=0.0):
    rig = rig0.copy()
    rig.animation_data_clear()
    scene.collection.objects.link(rig)
    b_ = [o.copy() for o in body0]                   # body and head
    for o in b_:
        scene.collection.objects.link(o)
        o.parent = rig
        o.modifiers["Armature"].object = rig
    rig.matrix_world = bpy.data.objects[name].matrix_world
    pose(rig, turns, None, (0, 0, drop))
    CREW.append((name, rig, b_))
    return rig, b_


for n in range(6):
    crew_at(f"Seat_{n + 1:02d}", sit(0, (-6, 4, 8, -3, 2, 6)[n], (0, -10, 4, 12, -6, 0)[n]), SEAT_DROP)
desk_hands = {"upper_arm_L": [(Y, 30), (X, -20)], "upper_arm_R": [(Y, -30), (X, -20)], "forearm_L": [(X, -74)], "forearm_R": [(X, -74)]}
crew_at("Stand_01", merged(stand()))
crew_at("Stand_02", merged(stand(1, 8)))
crew_at("Stand_03", merged(stand(), forearm_R=[(X, -80)], upper_arm_R=[(Y, -30), (X, -16)]))
bpy.context.view_layer.update()

# ---- fit: no part of a seated or standing officer inside the furniture, except where the body rests on the seat
from mathutils.bvhtree import BVHTree
show(REST, "WindowShutter_Open")
scene.frame_set(60)
bpy.context.view_layer.update()
deps = bpy.context.evaluated_depsgraph_get()


def world_tree(obs):
    vs, fs = [], []
    for o in obs:
        ev = o.evaluated_get(deps)
        me = ev.to_mesh()
        n0 = len(vs)
        vs += [ev.matrix_world @ v.co for v in me.vertices]
        fs += [tuple(i + n0 for i in p.vertices) for p in me.polygons]
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(vs, fs), vs


room_tree, _ = world_tree(seen)
for name, rig, b_ in CREW:
    tree, vs = world_tree(b_)
    hits = {i for i, _ in tree.overlap(room_tree)}
    where = sorted({round(c, 1) for i in list(hits)[:400] for c in [tree.find_nearest(vs[0])[0].z * 0 + 0]}) if False else len(hits)
    print("FIT", name, "touching faces", where, "headroom", round((room_tree.ray_cast(rig.matrix_world.translation + Z * (1.86 if name.startswith("Stand") else 1.45), Z)[3] or 9) + (1.86 if name.startswith("Stand") else 1.45), 2))
for name, eye_h, y in (("Seat_01", 1.26, -.10), ("Stand_01", 1.68, -.10)):
    e = bpy.data.objects[name].matrix_world @ Vector((0, y, eye_h))
    panes = [window @ Vector((x, yy, .12)) for x in (-1.8, 0, 1.8) for yy in (-1.0, 0, 1.0)]
    trees = world_tree([o for o in seen if o.name != "WindowPanes"])[0]
    free = sum(trees.ray_cast(e + (p - e).normalized() * .12, (p - e).normalized(), (p - e).length - .12)[0] is None for p in panes)
    print("VIEW", name, f"{free} of {len(panes)} sample points on the window in clear sight")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "unspoken_answer_bridge.blend"))
asked = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def view(name, eye, at, lens, *clips):
    if asked and name not in asked:
        return
    show(REST, *clips)
    scene.frame_set(60)
    cam.data.lens, cam.data.clip_start = lens, .03
    eye, at = Vector(eye), Vector(at)
    cam.matrix_world = basis((at - eye).cross(Z), eye - at, eye)
    render(name)


before = set(bpy.data.objects)                       # the Assembly's home world hangs outside the window
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "home-system", "bodies", "halfword.glb"))
world = [o for o in bpy.data.objects if o not in before]
bpy.context.view_layer.update()
heads = [o for o in world if o.parent not in world]
wp = [o.matrix_world @ Vector(c) for o in world if o.type == "MESH" for c in o.bound_box]
size_ = max(max(p[i] for p in wp) - min(p[i] for p in wp) for i in range(3))
far = Vector((-215, -290, 38))
for o in heads:
    o.matrix_world = T(*far) @ R(35, "X") @ R(20, "Z") @ Matrix.Scale(150 / size_, 4) @ o.matrix_world
lamp("Lowlight", far + Vector((130, 90, 70)), 3.0e6, (1, .80, .66), 6)
view("12_bridge_wide", (2.55, 2.75, 4.15), (-.75, -2.6, 2.05), 18, "WindowShutter_Open")
s1, w1, _ = seats[2]
view("13_bridge_station", s1 @ Vector((-w1 * 1.38, .12, 1.62)), s1 @ Vector((w1 * .10, -.55, .98)), 20, "WindowShutter_Open", "Visors_Lower")
bpy.data.materials["Window pane"].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0     # no lamp reflections that look like moons
view("14_bridge_view", (3.0, -2.0, 3.95), (-.55, -4.5, 3.35), 20, "WindowShutter_Open")
print("BUILD OK")
