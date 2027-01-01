"""Builds the three things the joined carry. None of them can hurt anyone; that is the worst thing about them.

    python ../tools/run_blender.py build_equipment.py glb | 19 [final]

settling_hand.glb     close range: a cuff of five soft fingers on a short haft. It closes, stills the muscles, and waits.
distant_courtesy.glb  long range, two hands: throws a slow ring of the same field, which settles round a person and holds them
discerner.glb         a reader that weighs a thing or a person: worth keeping, or worth taking apart

Origin at the main grip, forward -Y, up +Z.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *


def handle(g, M, long=.135, r=.0165):
    """Grip along local Z: a swelling pale stem with a black inlay cut to the palm, and a thumb pad."""
    z = np.linspace(0, 1, 11)
    prof = [((q - .5) * long * 1.12, r * (.98 + .16 * math.sin(math.pi * q) - .14 * abs(2 * q - 1) ** 3)) for q in z]
    g.lathe(M, prof, PORCELAIN, n=20, sx=1.0, sy=1.28)
    for i in range(9):
        h = (i - 4) * long * .098
        k = r * (1.10 + .02 * math.cos(i - 4))
        g.lathe(M, [(h - .0052, k), (h - .004, k + .0012), (h + .004, k + .0012), (h + .0052, k)], BLACK, (None, None), 20, sy=1.28)


def finish(name, root, col):
    collider(f"Collision_{name}", root, col)
    n = triangles(root)
    print(f"BUILD {name} triangles {n:,}", "OK" if 2000 <= n <= 10000 else "CHECK LIMIT")
    export(f"{name}.glb", root)


def settling_hand():
    fresh(2)
    root = empty("Settling_Hand", None, size=.1)
    g = Geo()
    back = aim((0, 0, 0), (0, -1, 0), (0, 0, 1))
    handle(g, back, .15)
    g.lathe(back, [(-.150, .004), (-.146, .013), (-.128, .0185), (-.092, .018), (-.080, .0165)], PORCELAIN, n=20)       # power cell cap
    g.lathe(back, [(-.112, .0184), (-.110, .0194), (-.106, .0194), (-.104, .0184)], ROSE, (None, None), 20)
    g.lathe(back, [(.080, .0165), (.088, .030), (.096, .0335), (.104, .030), (.112, .020)], PORCELAIN, n=28, sx=1.15)     # guard
    neck = [(0, -.108, 0), (0, -.17, .004), (0, -.235, .018), (0, -.285, .026)]
    g.wire(neck, [.0175, .0145, .0145, .021], PORCELAIN, 16)
    g.wire([(0, y, z - .0145) for _, y, z in neck], [.005, .005, .005, .005], BLACK, 8)
    g.wire([(0, y, z + .0150) for _, y, z in neck[:3]], .0022, ROSE, 6)
    c = V((0, -.315, .026))
    g.ball(T(*c), (.040, .034, .024), PORCELAIN, 24, 12)
    g.ball(T(0, -.340, .026), (.024, .016, .015), BLACK, 18, 8)
    g.slab(aim((0, -.045, .0195), (0, 0, 1), (0, 1, 0)), oval(.012, .024, 2.4, 14), 0, .0035, BLACK, .001)                # thumb pad
    g.slab(aim((0, -.045, .0195), (0, 0, 1), (0, 1, 0)), oval(.004, .012, 2, 10), .0034, .0042, ROSE, .0005, bottom=False)
    for k in range(3):                                # charge left: three beads
        g.ball(T(0, -.086 - .010 * k, .0335 - .002 * abs(k - 1)), .0024, ROSE if k < 2 else DIM, 8, 6)
    g.obj("Body", root, angle=50)
    f = Geo()                                         # one finger: two curved pads on a pivot, soft black inside
    p = [(0, 0, 0), (0, -.045, .022), (0, -.095, .030), (0, -.140, .020), (0, -.168, -.002)]
    f.wire(p, [.0090, .0088, .0080, .0070, .0045], PORCELAIN, 12)
    f.wire([(0, y - .001, z - .0065) for _, y, z in p[1:]], [.0058, .0060, .0052, .0030], BLACK, 10)
    f.wire([(0, y - .002, z - .0118) for _, y, z in p[2:4]], .0016, ROSE, 6)
    f.ball(None, .0115, METAL, 14, 8)
    f = f.mesh("Finger", 60)
    for i in range(5):
        a = math.radians(72 * i + 90)
        o = V((math.cos(a), 0, math.sin(a)))
        base = frame(c + V((0, -.012, 0)) + V((o.x * .034, 0, o.z * .020)), o.cross(V((0, 1, 0))) * -1, V((0, 1, 0)), o)
        if base.to_3x3().determinant() < 0:
            base = frame(base.translation, o.cross(V((0, 1, 0))), V((0, 1, 0)), o)
        piv = inst(f"Finger_{i + 1}", f, root, base)
        q0 = base.to_quaternion()
        animate(piv, "Hand_Close", "rotation_quaternion", [(1, q0), (24 + 2 * i, q0 @ Matrix.Rotation(math.radians(24), 3, "X").to_quaternion())])
    facing("Grip_Main", root, (0, 0, 0), (0, 0, -1), (0, -1, 0), size=.03)               # thumb toward the working end, knuckles down
    facing("Tip", root, (0, -.40, .026), (0, -1, 0), size=.03)
    facing("Holster", root, (0, -.15, -.016), (0, 0, -1), (0, -1, 0), size=.03)
    finish("settling_hand", root, [(s * x, y, z) for s in (-1, 1) for x, y, zz in ((.02, .15, .02), (.02, -.2, .02), (.075, -.36, .07), (.05, -.49, .06)) for z in (-zz + .01, zz + .02)])


def distant_courtesy():
    fresh(3)
    root = empty("Distant_Courtesy", None, size=.1)
    g = Geo()
    grip = frame((0, .012, -.012), (1, 0, 0), (0, math.cos(.28), -math.sin(.28) * -1), (0, 0, 1))
    tilt = R(-16, "X")
    handle(g, T(0, .008, -.010) @ tilt, .13)
    B = 0.098                                         # bore height over the grip
    spine = [(0, .345, .010), (0, .30, .050), (0, .20, .084), (0, .06, .098), (0, -.10, .100), (0, -.26, .100), (0, -.36, .098)]
    prof_r = [.016, .024, .030, .034, .032, .026, .022]
    g.wire(spine, prof_r, PORCELAIN, 20)
    g.wire([(0, .345, .010), (0, .362, -.020), (0, .350, -.062), (0, .322, -.082)], [.016, .017, .016, .009], PORCELAIN, 14)   # shoulder curve
    g.wire([(0, .368, .004), (0, .379, -.022), (0, .366, -.060)], [.008, .011, .007], BLACK, 12)
    g.wire([(0, .072, .072), (0, .040, .050), (0, .012, .050)], [.022, .019, .016], PORCELAIN, 14)
    g.wire([(0, -.030, .072), (0, -.052, .022), (0, -.030, -.030), (0, .004, -.040)], [.007, .0055, .005, .005], PORCELAIN, 10)   # guard round the trigger
    g.wire([(0, -.016, .060), (0, -.024, .038), (0, -.018, .018)], [.005, .0045, .0035], BLACK, 8)
    for s in (-1, 1):                                 # one flowing black line along each side, light inside it
        P = [(s * (r * .96), y, z - .004) for (_, y, z), r in zip(spine[1:], prof_r[1:])]
        g.wire(P, .0048, BLACK, 8)
        g.wire([(x + s * .0042, y, z) for x, y, z in P[1:-1]], .0014, ROSE, 5)
    for k in range(6):                                # field coils, growing toward the front
        y = -.115 - .042 * k
        r = .036 + .0032 * k
        g.torus(aim((0, y, .100), (0, -1, 0)), r, .0052, METAL if k % 2 else PORCELAIN, 28, 8)
        for a in (90, 210, 330):
            q = math.radians(a)
            g.tube((.022 * math.cos(q), y, .100 + .022 * math.sin(q)), (r * math.cos(q), y, .100 + r * math.sin(q)), .003, BLACK, 6)
    g.torus(aim((0, -.390, .100), (0, -1, 0)), .062, .0085, PORCELAIN, 40, 10)         # the ring it lets go of is the size of this one
    g.torus(aim((0, -.397, .100), (0, -1, 0)), .062, .0040, ROSE, 40, 6)
    for a in (30, 150, 270):
        q = math.radians(a)
        g.wire([(.020 * math.cos(q), -.345, .098 + .020 * math.sin(q)), (.046 * math.cos(q), -.372, .1 + .046 * math.sin(q)), (.058 * math.cos(q), -.388, .1 + .058 * math.sin(q))], [.007, .0065, .006], PORCELAIN, 8)
    g.lathe(aim((0, -.350, .098), (0, -1, 0)), [(0, .021), (.018, .016), (.020, .010), (.012, .007)], [METAL, METAL, BLACK], (None, ROSE), 20)
    g.wire([(0, -.13, .066), (0, -.175, .052), (0, -.235, .052), (0, -.275, .062)], [.012, .016, .016, .011], PORCELAIN, 14)     # off-hand rest
    for k in range(6):
        g.torus(aim((0, -.178 - .011 * k, .052), (0, -1, 0)), .0162, .0014, BLACK, 18, 5)
    g.wire([(0, .06, .128), (0, .05, .158), (0, -.01, .164)], [.007, .006, .006], PORCELAIN, 8)       # sight: an open ring and a hanging bead
    g.torus(aim((0, -.012, .186), (0, -1, 0)), .021, .003, PORCELAIN, 28, 8)
    g.ball(T(0, -.012, .186), .0022, ROSE, 8, 6)
    g.tube((0, -.012, .166), (0, -.012, .184), .0008, BLACK, 5)
    g.slab(aim((0, .125, .1255), (0, .25, 1), (0, 1, 0)), oval(.034, .060, 3, 20), 0, .004, BLACK, .001)
    for k in range(4):
        g.wire([(x, .105 + .012 * k + .002 * math.sin(x * 500 + k), .1345 - .0030 * k) for x in np.linspace(-.011, .011, 7)], .0007, ROSE, 4)
    g.torus(aim((0, .19, .055), (0, 0, 1)) @ R(90, "Y"), .010, .0022, METAL, 16, 6)
    g.obj("Body", root, angle=50)
    g = Geo()                                         # power cell slides out underneath, behind the grip
    m = aim((0, 0, 0), (0, .35, -1), (0, 1, 0))
    g.lathe(m, [(-.030, .013), (-.026, .016), (.030, .016), (.040, .019), (.050, .017), (.055, .009)], [METAL, METAL, PORCELAIN, PORCELAIN, PORCELAIN], n=20)
    g.lathe(m, [(.006, .0158), (.008, .0172), (.014, .0172), (.016, .0158)], ROSE, (None, None), 20)
    cell = g.obj("Power_Cell", root, (0, .165, .052))
    d = V((0, .35, -1)).normalized()
    animate(cell, "Cell_Eject", "location", [(1, cell.location.copy()), (8, cell.location + d * .006), (30, cell.location + d * .105)])
    facing("Grip_Main", root, (0, 0, 0), (0, -1, 0), size=.03)
    facing("Grip_Off", root, (0, -.205, .052), (0, -1, 0), size=.03)
    facing("Muzzle", root, (0, -.400, .100), (0, -1, 0), size=.03)
    facing("Holster", root, (0, .10, .13), (0, 0, 1), (0, -1, 0), size=.03)
    finish("distant_courtesy", root, [(s * x, y, z) for s in (-1, 1) for x, y, z in ((.03, .375, -.08), (.03, .375, .05), (.03, .06, .20), (.065, -.40, .165), (.065, -.40, .035), (.02, .0, -.08), (.02, .2, -.02))])


def discerner():
    fresh(4)
    root = empty("Discerner", None, size=.1)
    g = Geo()
    handle(g, T(0, 0, 0) @ R(-10, "X"), .12)
    g.lathe(R(-10, "X"), [(-.082, .006), (-.078, .014), (-.064, .0165)], PORCELAIN, n=20)
    g.wire([(0, -.012, .064), (0, -.022, .085), (0, -.030, .104)], [.0165, .013, .016], PORCELAIN, 16)
    H = aim((0, -.030, .150), (0, -1, .10), (0, 0, 1))      # head: Z looks forward
    g.lathe(H, [(-.024, .020), (-.020, .044), (-.004, .053), (.010, .052), (.018, .046), (.018, .040), (.010, .037)], [PORCELAIN] * 4 + [BLACK] * 2, (None, BLACK), 44)
    g.ball(H @ T(0, 0, .010), (.034, .034, .012), BLACK, 28, 8)
    g.torus(H @ T(0, 0, .0185), .0255, .0014, ROSE, 40, 6)
    g.torus(H @ T(0, 0, .021), .0145, .0011, ROSE, 32, 6)
    g.ball(H @ T(0, 0, .0215), .0045, ROSE, 12, 8)
    D = H @ T(0, 0, -.0205) @ R(180, "Y")             # display toward the holder: two columns, kept and not kept
    g.lathe(D, [(0, .042), (.004, .040), (.005, .036)], PORCELAIN, (None, BLACK), 40)
    for s in (-1, 1):
        for k in range(5):
            w = (.011, .006, .010, .004, .008)[(k * 2 + (s > 0)) % 5]
            g.box(D @ T(s * .012, .018 - .009 * k, .0056), (w, .0022, .0010), ROSE if s > 0 else WHITE)
    g.box(D @ T(0, 0, .0056), (.0008, .050, .0008), DIM)
    g.slab(aim((0, .0215, .046), (0, 1, .1), (0, 0, 1)), oval(.011, .018, 2.4, 14), -.004, .002, BLACK, .001)
    g.torus(T(0, .008, -.086) @ R(90, "Y"), .008, .0018, METAL, 16, 6)
    g.obj("Body", root, angle=50)
    f = Geo()                                         # petals that lift and turn outward to listen
    f.slab(None, np.array([(x, y) for x, y in oval(.030, .044, 2.2, 22, 0, .024)]), 0, .0035, PORCELAIN, .0015)
    f.slab(None, oval(.014, .028, 2, 16, 0, .026), .0034, .0044, BLACK, .0005, bottom=False)
    f.wire([(0, .012, .0047), (0, .040, .0047)], .0008, ROSE, 5)
    f.lathe(aim((-.008, 0, .001), (1, 0, 0)), [(0, .0032), (.016, .0032)], METAL, n=10)
    f = f.mesh("Petal")
    for i in range(6):
        base = H @ R(60 * i, "Z") @ T(0, .0525, .006) @ R(-90, "X") @ R(180, "Y")
        base = H @ R(60 * i, "Z") @ T(0, .0540, -.018) @ R(84, "X")
        p = inst(f"Petal_{i + 1}", f, root, base)
        q0 = base.to_quaternion()
        animate(p, "Sensor_Open", "rotation_quaternion", [(1 + 2 * i, q0), (26 + 2 * i, q0 @ Matrix.Rotation(math.radians(-62), 3, "X").to_quaternion())])
    facing("Grip_Main", root, (0, 0, 0), (0, -1, 0), size=.03)
    facing("Sensor", root, tuple(H @ V((0, 0, .03))), (0, -1, .10), size=.03)
    facing("Holster", root, (0, .008, -.094), (0, 0, -1), (0, -1, 0), size=.03)
    finish("discerner", root, [(s * x, y, z) for s in (-1, 1) for x, y, z in ((.02, .03, -.09), (.02, -.03, -.09), (.056, -.065, .10), (.056, .0, .10), (.03, -.07, .205), (.03, .0, .205))])


if __name__ == "__main__":
    if not PICK or "glb" in PICK:
        settling_hand(), distant_courtesy(), discerner()
    if PICK and wanted("19_equipment"):
        fresh()
        st = Stage(lens=70, bloom=.12)
        st.studio(False)
        st.floor.scale = (.2, .2, .2)
        only()
        a, b, c = (bring_in(f"{n}.glb") for n in ("settling_hand", "distant_courtesy", "discerner"))
        a.matrix_world = T(-.34, .10, .030) @ R(-62, "Z") @ R(0, "Y")
        b.matrix_world = T(.16, .16, .036) @ R(-78, "Z") @ R(90, "Y")
        c.matrix_world = T(.30, -.20, .055) @ R(-35, "Z") @ R(-78, "X")
        only("Sensor_Open")
        bpy.context.scene.frame_set(40)
        bpy.context.view_layer.update()
        obs = [o for r in (a, b, c) for o in visible_meshes(r)]
        for r in (a, b, c):                           # rest each on the surface
            low = min(p.z for p in corners(visible_meshes(r)))
            v = min((o.matrix_world @ q.co).z for o in visible_meshes(r) for q in o.data.vertices)
            r.location.z -= v - .001
        bpy.context.view_layer.update()
        st.frame_up((-.10, -.75, 1.0), (-.8, -.4, 1.2), (.7, .9, .8), corners(obs), .07)
        st.shoot("19_equipment")
