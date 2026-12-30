"""Builds the Loose Tide's EVA suit on the Pellin body: same skeleton, sealed, with a thruster pack.

Run:  python run_blender.py build_eva_suit.py      (SHOTS=22,24 renders only those pictures, DRAFT=1 draws them small)

Writes pellin_eva.glb, pellin_eva.blend and renders/22 to 24. Clips: EVA_Float and EVA_Walk loop; EVA_Reach and
Visor_Close play once. Picture 24 needs borrowed_fortune.glb.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pellin_kit import *                         # noqa: E402,F403

scene = start(121)
CLOTH, SHELL, JOINT, MUSTARD, CORALP, CLEAR, LAMP = range(7)
visor = material("Clear visor", (.55, .85, .90), 0, .08)
visor.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .14
visor.surface_render_method = "BLENDED"
SM = [material("Suit turquoise", (.085, .32, .31), .05, .7), material("Suit shell grey", (.40, .41, .39), .25, .45), material("Joint rubber", (.030, .032, .036), .1, .55),
      material("Suit mustard", (.58, .33, .055), .2, .5), material("Suit coral", (.60, .175, .125), .2, .5), visor, material("Suit lights", (.35, .85, 1.0), 0, .4, 2.5)]
KIT = [CLOTH, SHELL, CORALP, MUSTARD, SHELL, JOINT, LAMP, LAMP, LAMP, LAMP, LAMP]     # kit material order -> suit materials


class Suit(Skin):
    def part(self, make, bones):
        """Kit parts arrive in the ship's material order; repaint them in the suit's."""
        old = set(self.bm.faces)
        super().part(make, bones)
        for f in self.bm.faces:
            if f not in old:
                f.material_index = KIT[f.material_index]


s = Suit(SM)
arm = rig("PellinEVA")

# ---------------------------------------------------------------- body
BODY = [(z, a + (.026 if z > .7 else .018), b + (.030 if z > .7 else .020), c) for z, a, b, c in TORSO]
s.stack(BODY, CLOTH, ["hips", "spine", "chest", "thigh_L", "thigh_R"], sides=40, per=4)
CORE = [(.925, .120, .092, 0), (.945, .160, .128, 0), (1.03, .178, .132, 0), (1.085, .166, .122, .004), (1.115, .128, .112, .006), (1.135, .112, .108, .006)]
s.stack(CORE, SHELL, ["chest"], sides=40, per=3)                     # hard upper torso
for z in (.885, .905):                                               # waist bellows
    s.loops([[on(BODY, z, a, g) for a in turn(40)] for z, g in ((z - .008, .000), (z - .004, .012), (z + .004, .012), (z + .008, .000))], JOINT, ["spine", "chest"], cap=False)
s.loops([[on(BODY, z, a, g) for a in turn(40)] for z, g in ((.822, 0), (.824, .013), (.856, .013), (.858, 0))], MUSTARD, ["hips", "spine"], cap=False)
s.part(lambda b: lathe(b, T(0, .004, 0), [(1.125, .118), (1.128, .128), (1.150, .128), (1.153, .120), (1.178, .120), (1.182, .108)], [METAL, METAL, METAL, MUST, MUST], 32), ["chest"])

# ---------------------------------------------------------------- helmet
HC, HR = V((0, 0, 1.312)), .162                                   # clears the ears and an open mouth by more than a centimetre


def dome(r, a0, a1, e0, e1, na, ne, zs=1.0):
    """Patch of the helmet sphere; azimuth 0 is straight ahead."""
    return [[HC + V((r * math.sin(a) * math.cos(e), -r * math.cos(a) * math.cos(e), r * zs * math.sin(e))) for a in np.linspace(a0, a1, na)] for e in np.linspace(e0, e1, ne)]


AZ, E0, E1 = math.radians(82), math.radians(-40), math.radians(58)
s.loops(dome(HR, -AZ, AZ, E0, E1, 25, 13), CLEAR, ["head"], cap=False, closed=False)
back = dome(HR + .004, AZ, 2 * math.pi - AZ, math.radians(-68), math.radians(89), 27, 16)
s.loops(back, SHELL, ["head"], cap=False, closed=False)
s.loops(dome(HR + .004, -AZ, AZ, E1, math.radians(89), 25, 5), SHELL, ["head"], cap=False, closed=False)
s.loops(dome(HR + .004, -AZ, AZ, math.radians(-68), E0, 25, 4), SHELL, ["head"], cap=False, closed=False)
rim = [HC + V((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * (HR + .004) for a, e in
       [(-AZ + 2 * AZ * i / 32, E0) for i in range(32)] + [(AZ, E0 + (E1 - E0) * i / 20) for i in range(20)] +
       [(AZ - 2 * AZ * i / 32, E1) for i in range(32)] + [(-AZ, E1 - (E1 - E0) * i / 20) for i in range(20)]]
s.part(lambda b: [bar(b, p, q, .012, METAL) for p, q in zip(rim, rim[1:] + rim[:1])], ["head"])
for sx in (-1, 1):                                                   # ear pivots and lamps
    s.part(lambda b: (lathe(b, facing(HC + V((sx * (HR + .002), 0, 0)), (sx, 0, 0)), [(0, .036), (.014, .034), (.020, .022)], [MUST, MUST], 18),
                      cbox(b, T(sx * .127, -.052, 1.424) @ Matrix.Rotation(sx * .1, 4, "Z"), (.044, .070, .036), TURQ, .008),
                      box(b, T(sx * .1305, -.089, 1.424) @ Matrix.Rotation(sx * .1, 4, "Z"), (.032, .006, .024), WARM)), ["head"])

# ---------------------------------------------------------------- limbs
for t, sx in (("L", 1), ("R", -1)):
    d, o = V((sx * ARM.x, 0, ARM.z)), V((sx * SHOULDER.x, 0, SHOULDER.z))
    up, fo = f"upper_arm_{t}", f"forearm_{t}"
    s.tube(o, d, [(-.040, .030, .028), (-.010, .066, .062), (.04, .068, .065), (.12, .060, .058), (.20, .055, .054), (.27, .056, .055), (.34, .054, .052), (.43, .046, .044), (.488, .043, .041)],
           CLOTH, [f"shoulder_{t}", up, fo], sides=22, per=3)
    for q, r, bones in ((.030, .074, [up]), (.052, .073, [up]), (.074, .071, [up]), (.236, .062, [up, fo]), (.257, .063, [up, fo]), (.278, .062, [up, fo])):
        s.tube(o, d, [(q - .008, r - .010, r - .012), (q - .004, r, r - .002), (q + .004, r, r - .002), (q + .008, r - .010, r - .012)], JOINT, bones, sides=20, per=1, cap=False)
    s.tube(o, d, [(.110, .064, .062), (.112, .069, .067), (.196, .064, .063), (.198, .058, .057)], SHELL if t == "R" else CORALP, [up], sides=20, per=1, cap=False)
    s.tube(o, d, [(.474, .046, .044), (.476, .054, .052), (.500, .054, .052), (.502, .044, .042)], MUSTARD, [fo], sides=20, per=1)
    hand(s, t, sx, JOINT, .0055)
    leg = [f"thigh_{t}", f"shin_{t}"]
    s.stack([(.186, .052, .058, .008), (.215, .059, .065, .008), (.30, .064, .068, .003), (.385, .068, .072, -.004), (.50, .074, .080, -.002), (.60, .080, .092, .002), (.67, .078, .098, .004), (.73, .060, .080, .004)],      # ends just inside the boot top
            CLOTH, leg, x=sx * .086, sides=24)
    for z, bones in ((.355, leg), (.382, leg), (.409, leg), (.630, ["hips", leg[0]]), (.655, ["hips", leg[0]])):
        g = .010 if z < .5 else .011
        row = lambda z, g: [on([(.10, .050, .058, .010), (.20, .058, .064, .008), (.30, .064, .068, .003), (.385, .068, .072, -.004), (.50, .074, .080, -.002), (.60, .080, .092, .002), (.67, .078, .098, .004), (.73, .060, .080, .004)], z, a, g) + V((sx * .086, 0, 0)) for a in turn(24)]
        s.loops([row(z - .010, 0), row(z - .005, g), row(z + .005, g), row(z + .010, 0)], JOINT, bones, cap=False)
    s.loops([[p for p in row(z, g)] for z, g in ((.470, 0), (.472, .008), (.585, .008), (.587, 0))], SHELL if t == "L" else MUSTARD, [leg[0]], cap=False)
    foot = [f"shin_{t}", f"foot_{t}"]                                # magnetic boots
    s.stack([(0, .052, .120, -.034), (.022, .054, .122, -.034), (.024, .056, .124, -.034), (.050, .054, .114, -.030), (.080, .052, .086, -.012), (.115, .052, .064, .006), (.19, .061, .068, .008), (.205, .061, .068, .008)],
            SHELL, foot, x=sx * .086, sides=24, per=2)
    s.stack([(0, .054, .122, -.034), (.001, .058, .128, -.034), (.019, .058, .128, -.034), (.020, .054, .122, -.034)], JOINT, foot, x=sx * .086, sides=24, per=1)
    s.part(lambda b: [box(b, T(sx * .086, y, .0105), (.1168 if y > 0 else .108, .030, .007), CYAN) for y in (-.120, .050)], [f"foot_{t}"])

# ---------------------------------------------------------------- chest controls, belt gear, pack
C = facing((0, -.137, 1.030), (0, -1, .12))
s.part(lambda b: (cbox(b, C, (.150, .090, .040), PALE, .010), box(b, C @ T(-.030, .012, .021), (.060, .034, .004), CYAN),
                  [lathe(b, C @ T(x, y, .020), [(0, .011), (.012, .010)], [m], 12) for x, y, m in ((.030, .018, CORAL), (.056, .018, MUST), (.043, -.018, DARK))],
                  tube(b, [C @ V((-.060, -.020, .010)), C @ V((-.060, -.060, .012)), V((-.120, -.100, .930)), V((-.150, .020, .900)), V((-.120, .130, .930))], .010, DARK, 8, .03),
                  tube(b, [C @ V((.060, .020, .010)), C @ V((.085, .050, .000)), V((.130, -.080, 1.110)), V((.150, .060, 1.120))], .010, CORAL, 8, .03)), ["chest"])
TETHER = V((.075, -.140, .840))
RING = facing(TETHER, (.5, -1, 0))
s.part(lambda b: (cbox(b, RING @ T(0, 0, -.006), (.040, .036, .016), METAL, .004),
                  [bar(b, RING @ V((.024 * math.cos(a), .024 * math.sin(a) - .020, .010)), RING @ V((.024 * math.cos(a + math.pi / 5), .024 * math.sin(a + math.pi / 5) - .020, .010)), .008, METAL)
                   for a in (k * math.pi / 5 for k in range(10))]), ["hips"])
for sx in (-1, 1):                                                   # tool loops
    F = facing((sx * .160, .010, .825), (sx, 0, 0))
    s.part(lambda b: (cbox(b, F, (.060, .050, .014), DARK, .004), tube(b, [F @ V((-.020, -.020, .004)), F @ V((-.020, -.070, .014)), F @ V((.020, -.070, .014)), F @ V((.020, -.020, .004))], .005, MUST, 7, .015)), ["hips"])
rcs = []


def pack(b):
    cbox(b, T(0, .205, 1.000), (.280, .130, .330), PALE, .030)
    cbox(b, T(0, .275, 1.010), (.180, .030, .200), TURQ, .012)
    for x, m in ((-.062, CORAL), (.062, METAL)):                     # two odd bottles, strapped on underneath
        tank(b, facing((x, .200, .735), (0, 0, 1), (0, 1, 0)), .052, .150, m, 1, 16, DARK)
    for z in (1.075, .925):
        box(b, T(0, .292, z), (.110, .006, .014), CYAN)
    for sx in (-1, 1):
        for z in (1.215, .790):                                      # arms to the four thruster pods
            bar(b, (sx * .100, .205, 1.08 if z > 1 else .90), (sx * .200, .205, z), .030, METAL)
            thrusters(b, facing((sx * .205, .205, z), (sx, 0, 0)), .075, ((1, 0), (-1, 0), (0, 1), (0, -1), (0, 0)), rcs)


s.part(pack, ["chest"])
s.build("PellinEVA_Suit", arm)
new_head(arm, clips=True)
hands(arm)
for i, (p, d) in enumerate(rcs):
    attach(arm, "chest", f"RCS_{i + 1:02d}", p, d, (0, 0, 1) if abs(d.z) < .9 else (0, 1, 0), .05)
attach(arm, "hips", "Tether", TETHER + V((.015, -.015, -.02)), (.5, -1, 0))
for t, sx in (("L", 1), ("R", -1)):
    attach(arm, "head", f"Lamp_{t}", (sx * .131, -.095, 1.424), (0, -1, -.05))
capsule = collider("Collision_Suit", arm, [V((r * math.cos(a), .06 + r * math.sin(a), z)) for z, r in ((0, .16), (.12, .27), (1.36, .27), (1.50, .12)) for a in turn(12)])

# sun shield: stowed over the crown, swings down over the clear visor
bm = bmesh.new()
rows = [dome(r, -AZ * .98, AZ * .98, math.radians(-30), math.radians(52), 21, 9) for r in (HR + .0135, HR + .0165)]
for k, g in enumerate(rows):
    vs = [[bm.verts.new(p) for p in row] for row in g]
    for a, b in zip(vs, vs[1:]):
        for i in range(20):
            f = bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
            f.smooth = True
    rows[k] = vs
edge = lambda g: g[0] + [r[-1] for r in g[1:]] + g[-1][-2::-1] + [r[0] for r in g[-2:0:-1]]
e0, e1 = edge(rows[0]), edge(rows[1])
for i in range(len(e0)):
    bm.faces.new((e0[i], e0[(i + 1) % len(e0)], e1[(i + 1) % len(e0)], e1[i]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bmesh.ops.translate(bm, verts=bm.verts, vec=-HC)
mesh = bpy.data.meshes.new("SunShield")
bm.to_mesh(mesh)
bm.free()
gold = SM[MUSTARD]
mesh.materials.append(gold)
shade = link(bpy.data.objects.new("SunShield", mesh), arm)
hinge = attach(arm, "head", "SunShield_Hinge", HC, (0, -1, 0))
shade.parent = hinge
unwrap(hinge)
STOWED = (math.radians(-88), 0, 0)
clip(shade, "Visor_Close", "rotation_euler", [(1, STOWED), (30, (0, 0, 0))])
shade.rotation_euler = STOWED


# ---------------------------------------------------------------- clips
def drift(k):
    """k runs -1..1 through one slow float."""
    return {**pair(upper_arm=[(Y, 8 + 4 * k), (X, -24 + 3 * k)], forearm=[(TWIST, -20), (ELBOW, 42 - 6 * k)], fingers=[(Y, 24 + 4 * k)], fingertips=[(Y, 26)],
                   shin=[(X, 34 - 5 * k)], foot=[(X, 18)]),
            "thigh_L": [(X, -20 + 4 * k), (Y, -5)], "thigh_R": [(X, -10 - 4 * k), (Y, 5)], "spine": [(X, 3)], "chest": [(X, 3 - k), (Z, 2 * k)], "head": [(X, -6), (Z, -4 * k)]}


def step(l, r, kl, kr, sway):
    """One moment of a magnetic walk: thigh swings l and r, knee bends kl and kr."""
    return {**pair(upper_arm=[(Y, 22)], forearm=[(ELBOW, 34)], fingers=[(Y, 26)], fingertips=[(Y, 26)]),
            "upper_arm_L": [(Y, 22), (X, r * .5)], "upper_arm_R": [(Y, -22), (X, l * .5)],
            "thigh_L": [(X, l)], "thigh_R": [(X, r)], "shin_L": [(X, kl)], "shin_R": [(X, kr)], "foot_L": [(X, -l - kl)], "foot_R": [(X, -r - kr)],
            "spine": [(X, 6)], "chest": [(Y, sway), (X, 2)], "head": [(X, -4), (Y, -sway)]}


def drop(l, kl, r, kr):
    """Hip height that keeps the lower foot on the deck."""
    a, b = HIP - KNEE, KNEE - ANKLE
    f = lambda t, k: a * math.cos(math.radians(t)) + b * math.cos(math.radians(t + k))
    return (0, 0, max(f(l, kl), f(r, kr)) - a - b)


def reach(k, grip):
    e = lambda a, b: a + (b - a) * k
    d = drift(0)
    d["upper_arm_R"] = [((0, -1, 0), e(8, -38)), (X, e(-24, -62))]
    d["forearm_R"] = [((.7071, 0, .7071), e(20, 30)), ((-.7071, 0, .7071), e(42, 12))]
    d["fingers_R"], d["fingertips_R"] = [((0, -1, 0), grip)], [((0, -1, 0), grip)]
    d["chest"] = [(X, e(3, 8)), (Z, e(0, 14))]
    d["head"] = [(X, e(-6, -14)), (Z, e(0, -8))]
    return d


body_clip(arm, "EVA_Float", [(1, drift(0)), (31, drift(1)), (61, drift(0)), (91, drift(-1)), (121, drift(0))])
W = [(1, -20, 20, 4, 6, 0), (10, -9, 14, 8, 40, 3), (19, 4, -14, 4, 52, 4), (28, 14, -26, 3, 28, 2), (31, 20, -20, 6, 4, 0),
     (40, 14, -9, 40, 8, -3), (49, -14, 4, 52, 4, -4), (58, -26, 14, 28, 3, -2), (61, -20, 20, 4, 6, 0)]
body_clip(arm, "EVA_Walk", [(f, step(l, r, kl, kr, w), drop(l, kl, r, kr)) for f, l, r, kl, kr, w in W])
body_clip(arm, "EVA_Reach", [(1, reach(0, 24)), (22, reach(1, 2)), (32, reach(1, 72)), (50, reach(1, 74))])
pose(arm, {})
play()
export("pellin_eva", arm)
tally("pellin eva", arm)

# ---------------------------------------------------------------- pictures
cam = studio(scene)
pose(arm, stand())
write_tones("pellin_eva")
express(arm, smile=.5)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "pellin_eva.blend"))
capsule.hide_render = True
for name, frm in (("22_eva_front", (1.1, -3.6, 1.15)), ("23_eva_back", (-1.5, 3.4, 1.3))):
    if wanted(name):
        look(cam, frm, (0, .03, .755), 76)
        render(name)
if os.environ.get("SHOTS") and wanted("evapose"):
    for name, p, m in (("evapose1", drift(0), (0, 0, .2)), ("evapose2", step(-9, 14, 8, 40, 3), drop(-9, 8, 14, 40)), ("evapose3", reach(1, 72), (0, 0, .2))):
        pose(arm, p, None, m)
        shade.rotation_euler = (0, 0, 0) if name == "evapose2" else STOWED
        look(cam, (2.4, -2.9, 1.3), (0, 0, .85), 72)
        render(name)
    shade.rotation_euler = STOWED
if wanted("24_eva_spacewalk"):
    for o in list(bpy.data.objects):
        if o.name.startswith("Studio"):
            bpy.data.objects.remove(o)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, "borrowed_fortune.glb"))
    ship = [o for o in bpy.data.objects if o not in before]
    for o in ship:
        o.hide_render = o.type != "MESH" or is_data(o)
    play("Airlock_01_Open")
    scene.frame_set(45)
    bpy.context.view_layer.update()
    cam = space(scene)
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    key, rim, fill = suns()
    A = bpy.data.objects["Airlock_01"].matrix_world.translation
    pose(arm, reach(1, 60))
    arm.location = A + V((.95, -.10, -.95))
    arm.rotation_euler = (0, math.radians(-8), math.radians(-28))
    light("LockGlow", "POINT", 14, (1, .8, .6), A + V((-.6, 0, .4)), shadow_soft_size=.2)
    for k, d in ((key, (-.62, .55, -.56)), (rim, (.3, -.8, -.3)), (fill, (-.7, .7, -.2))):
        toward(k, d)
    look(cam, A + V((5.4, -4.6, 1.3)), A + V((.1, .25, .15)), 40)
    render("24_eva_spacewalk")
